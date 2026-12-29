#!/usr/bin/env python3
"""Fresh pre-order checks for hardware/design-revision.json; never export/order.

This is a low-volume, AI-led personal project. Every automated check must pass,
and the owner signs once per exact design (fingerprint) to accept first-build
risk. No outside engineer or reviewer is required. Exit 2 = blocked, 1 =
execution/input failure, 0 = files may be exported; ordering is a separate
owner decision. An unbuilt prototype is not a tested one.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from apply_erc_exclusions import approved_marker, sexpr, violations

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_REVIEWS = {'owner'}
ITEM_STATUSES = {'closed', 'open', 'requires_measurement', 'requires_supplier'}
# order_checklist: confirmed on the assembler's quote/order form, which needs
# the exported files first, so it is listed in the package but cannot block it.
DEFERRED_STAGES = {'order_checklist', 'hardware_validation', 'product_release'}
ITEM_STAGES = {'prototype_release'} | DEFERRED_STAGES


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def repository_file(root, value, base=None):
    """Resolve an existing, repo-contained file, not an external symlink/path."""
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError('Expected a repository-relative file: ' + repr(value))
    path = ((base or root) / value).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise ValueError('File escapes repository: ' + value)
    if not path.is_file():
        raise ValueError('Required design/evidence file missing: ' + str(path))
    return path


def load_design(root, metadata_path):
    metadata_path = metadata_path.resolve()
    metadata_path.relative_to(root.resolve())
    data = json.loads(metadata_path.read_text())
    if data.get('schema_version') != 1:
        raise ValueError('Unsupported design metadata schema_version')
    revision = data.get('revision', '')
    if not isinstance(revision, str) or not re.fullmatch(r'[A-Z][A-Z0-9._-]*', revision):
        raise ValueError('Invalid design revision')
    base = metadata_path.parent
    board = repository_file(root, data.get('board'), base)
    schematic = repository_file(root, data.get('schematic'), base)
    if board.suffix != '.kicad_pcb' or schematic.suffix != '.kicad_sch':
        raise ValueError('Metadata must name a KiCad board and schematic')
    project = repository_file(root, str(board.with_suffix('.kicad_pro').relative_to(root)))
    engineering = repository_file(root, data.get('engineering_items_file'), base)
    reviews = repository_file(root, data.get('reviews_file', 'preorder-reviews.json'), base)
    evidence = data.get('evidence_paths', [])
    if not isinstance(evidence, list):
        raise ValueError('evidence_paths must be a list of repository-relative files')
    return {
        'metadata': metadata_path, 'revision': revision, 'board': board,
        'schematic': schematic, 'project': project, 'engineering': engineering,
        'reviews': reviews, 'evidence': [repository_file(root, p) for p in evidence],
    }


def load_engineering(path):
    ledger = json.loads(path.read_text())
    if ledger.get('schema_version') != 1 or not isinstance(ledger.get('items'), list):
        raise ValueError('Engineering ledger requires schema_version 1 and an items list')
    for item in ledger['items']:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id'].strip():
            raise ValueError('Every engineering item requires an ID')
        if not isinstance(item.get('summary'), str) or not item['summary'].strip():
            raise ValueError('Every engineering item requires a summary')
        if not isinstance(item.get('evidence'), list):
            raise ValueError('Engineering evidence must be repository-relative file paths')
        stage = item.get('stage', 'prototype_release')
        if not isinstance(stage, str) or stage not in ITEM_STAGES:
            raise ValueError('Invalid engineering stage: ' + repr(stage))
    return ledger


def review_requirements(reviews):
    """Signature updates must not invalidate the fingerprint they sign."""
    return sorted(({'id': entry['id'], 'requirement': entry.get('requirement', '')}
                   for entry in reviews), key=lambda entry: entry['id'])


def generated_preflight(path):
    # Legacy convention plus a marker for new, arbitrarily named outputs.
    if path.suffix == '.json' and path.name.startswith('preflight'):
        return True
    if path.suffix == '.json':
        try:
            data = json.loads(path.read_text())
            return isinstance(data, dict) and data.get('report_type') == 'prototype_preflight'
        except (ValueError, UnicodeError):
            pass
    return False


def input_hashes(root, design, engineering, output=None):
    """Bind code, constraints, RF models/measurements, and technical reports.

    Approval signatures and generated preflight snapshots are separate records.
    Referenced evidence is hashed regardless of extension or directory.
    """
    paths = set()
    for directory in ('hardware', 'tools', 'firmware/bringup', 'docs', 'reports',
                      'validation', 'measurements', 'simulation', 'tests'):
        for path in (root / directory).rglob('*'):
            if not path.is_file() or any(part in {'.pio', '__pycache__', '.git', 'checkpoints'} for part in path.parts):
                continue
            if path.name.startswith('.') or path.suffix in {'.pyc', '.kicad_prl', '.lck'}:
                continue
            resolved = path.resolve()
            resolved.relative_to(root.resolve())
            if resolved == design['reviews'] or (output and resolved == output.resolve()):
                continue
            if not generated_preflight(path):
                paths.add(resolved)
    if (root / 'README.md').is_file():
        paths.add((root / 'README.md').resolve())
    paths.update(design[key] for key in ('metadata', 'board', 'schematic', 'project', 'engineering'))
    paths.update(design['evidence'])
    for item in engineering['items']:
        paths.update(repository_file(root, path) for path in item['evidence'])
    # Even when the ledger cites it: a signature must not invalidate itself.
    # Its requirement text is still bound through review_requirements().
    paths.discard(design['reviews'])
    for path in paths:
        if generated_preflight(path):
            raise ValueError('Generated preflight output is not engineering evidence: ' + str(path))
        if output and path == output.resolve():
            raise ValueError('Preflight output cannot overwrite an evidence input')
    return {str(path.relative_to(root.resolve())): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)}


def design_fingerprint(revision, hashes, requirements):
    return canonical_hash({'fingerprint_schema': 1, 'revision': revision,
                           'input_sha256': hashes, 'review_requirements': requirements})


def evaluate(erc, drc, bom, reviews, artifact=None, routes=None, *,
             fingerprint=None, revision=None, review_revision=None, engineering=None):
    blockers = []
    counts = {
        'erc_violations': sum(len(sheet['violations']) for sheet in erc['sheets']),
        'candidate_drc_violations': len(drc['violations']),
        'candidate_unconnected': len(drc['unconnected_items']),
        'populated_positions_without_exact_part': sum(
            int(row['Qty per board']) > 0 and not row['Proposed part'].strip() for row in bom),
    }
    if artifact is not None:
        counts['artifact_failed_checks'] = sum(not check['pass'] for check in artifact['checks'])
    if routes is not None:
        counts['route_screen_failed_checks'] = sum(not check['pass'] for check in routes['checks'])
    for name, value in counts.items():
        if value:
            blockers.append(f'{name}: {value}')
    if drc.get('schematic_parity'):
        blockers.append(f"candidate_schematic_parity: {len(drc['schematic_parity'])}")
    if not revision or review_revision != revision:
        blockers.append(f'Owner sign-off revision mismatch: expected {revision}, got {review_revision}')
    if not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-f]{64}', fingerprint):
        blockers.append('Current design fingerprint missing or invalid')
    by_id = {entry['id']: entry for entry in reviews}
    if len(by_id) != len(reviews):
        blockers.append('Duplicate owner sign-off IDs')
    for name in sorted(REQUIRED_REVIEWS):
        entry = by_id.get(name, {})
        if (entry.get('status') != 'approved' or not entry.get('reviewer', '').strip()
                or not entry.get('evidence', '').strip()):
            blockers.append(f'Owner sign-off pending: {name}')
        elif not fingerprint or entry.get('design_fingerprint') != fingerprint:
            blockers.append(f'Owner sign-off stale or unbound: {name}')
    if engineering is None:
        blockers.append('Engineering item ledger missing')
    else:
        if engineering.get('revision') != revision:
            blockers.append('Engineering item ledger revision mismatch')
        ids = [item['id'] for item in engineering['items']]
        if len(ids) != len(set(ids)):
            blockers.append('Duplicate engineering item IDs')
        counts['engineering_open_items'] = sum(item.get('status') != 'closed'
                                               for item in engineering['items'])
        counts['engineering_prototype_blockers'] = sum(
            item.get('status') != 'closed' and item.get('stage', 'prototype_release') == 'prototype_release'
            for item in engineering['items'])
        counts['engineering_deferred_items'] = len(deferred_items(engineering))
        for item in engineering['items']:
            status = item.get('status')
            stage = item.get('stage', 'prototype_release')
            if not isinstance(stage, str) or stage not in ITEM_STAGES:
                blockers.append(f"Engineering item invalid stage: {item['id']} ({stage})")
            if status not in ITEM_STATUSES:
                blockers.append(f"Engineering item invalid status: {item['id']} ({status})")
            elif status != 'closed' and stage == 'prototype_release':
                blockers.append(f"Engineering item unresolved: {item['id']} ({status})")
            elif status == 'closed' and not item.get('evidence'):
                blockers.append(f"Engineering item closure lacks evidence: {item['id']}")
    return counts, blockers


def deferred_items(engineering):
    """Keep order-form checks and bench tests visibly OPEN, never waive them."""
    return [item for item in engineering['items'] if item.get('status') != 'closed'
            and isinstance(item.get('stage', 'prototype_release'), str)
            and item.get('stage', 'prototype_release') in DEFERRED_STAGES]


def checked_json(command, destination, allowed=(0,)):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode not in allowed or not destination.is_file():
        raise RuntimeError('Check failed to execute: ' + ' '.join(map(str, command)) + '\n' +
                           result.stdout + result.stderr)
    return json.loads(destination.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kicad-cli', default='kicad-cli')
    parser.add_argument('--kicad-python', required=True, help='Python executable with pcbnew')
    parser.add_argument('--metadata', type=Path, default=ROOT / 'hardware/design-revision.json')
    parser.add_argument('--output', type=Path, help='Optional generated JSON report')
    args = parser.parse_args()
    if args.output and args.output.exists() and not generated_preflight(args.output):
        raise ValueError('Refusing to overwrite a file that is not a generated preflight report')
    design = load_design(ROOT, args.metadata)
    engineering = load_engineering(design['engineering'])
    reviews = json.loads(design['reviews'].read_text())
    requirements = review_requirements(reviews['reviews'])
    hashes = input_hashes(ROOT, design, engineering, args.output)
    fingerprint = design_fingerprint(design['revision'], hashes, requirements)
    version = subprocess.check_output([args.kicad_cli, 'version'], text=True).strip()
    with tempfile.TemporaryDirectory(prefix='cc1101-preflight-') as directory:
        directory = Path(directory)
        reports = {}
        for kind, source, mode in [('erc', design['schematic'], 'sch'),
                                   ('drc', design['board'], 'pcb')]:
            destination = directory / f'{kind}.json'
            reports[kind] = checked_json(
                [args.kicad_cli, mode, kind, '--format', 'json', '--output',
                 str(destination), str(source)], destination)
        fresh_xml = directory / 'fresh.xml'
        subprocess.run([args.kicad_cli, 'sch', 'export', 'netlist', '--format', 'kicadxml',
                        '--output', str(fresh_xml), str(design['schematic'])],
                       cwd=ROOT, check=True, capture_output=True, text=True)
        # Native exclusions are separately enumerated, never silently filtered
        # from the default ERC JSON. Only the exact datasheet-grounded ST marker
        # is allowed; every other exclusion blocks release.
        exclusion_path = directory / 'erc-exclusions.json'
        exclusions = checked_json(
            [args.kicad_cli, 'sch', 'erc', '--format', 'json', '--severity-exclusions',
             '--output', str(exclusion_path), str(design['schematic'])], exclusion_path)
        exclusion_items = violations(exclusions)
        exclusion_blockers = []
        if exclusion_items:
            try:
                if len(exclusion_items) != 1 or exclusion_items[0].get('excluded') is not True:
                    raise ValueError('Expected only the documented LM66100 ST/GND exclusion')
                approved_marker(exclusions, ET.parse(fresh_xml).getroot(),
                                sexpr(design['schematic'].read_text()))
            except (ValueError, KeyError) as error:
                exclusion_blockers.append('Unreviewed native ERC exclusion: ' + str(error))
        parity = directory / 'parity.json'
        reports['drc']['schematic_parity'] = checked_json(
            [args.kicad_python, 'hardware/audit_connectivity.py', str(fresh_xml),
             str(design['board']), str(parity)], parity, allowed=(0, 1))
        artifact_path = directory / 'artifact.json'
        artifact = checked_json(
            [args.kicad_python, 'hardware/audit_design.py', '--board', str(design['board']),
             '--netlist', str(fresh_xml), '--output', str(artifact_path)], artifact_path, allowed=(0, 1))
        route_path = directory / 'routes.json'
        routes = checked_json(
            [args.kicad_python, 'hardware/route_metrics.py', '--board', str(design['board']),
             '--project', str(design['project']), '--output', str(route_path)], route_path, allowed=(0, 1))
    with (ROOT / 'hardware/bom.csv').open() as file:
        bom = list(csv.DictReader(file))
    counts, blockers = evaluate(
        reports['erc'], reports['drc'], bom, reviews['reviews'], artifact, routes,
        fingerprint=fingerprint, revision=design['revision'], review_revision=reviews.get('revision'),
        engineering=engineering)
    blockers.extend(exclusion_blockers)
    counts['erc_intentional_exclusions'] = len(exclusion_items) if not exclusion_blockers else 0
    if input_hashes(ROOT, design, load_engineering(design['engineering']), args.output) != hashes:
        blockers.append('Design inputs changed during preflight; rerun')
    if json.loads(design['reviews'].read_text()) != reviews:
        blockers.append('Review records changed during preflight; rerun')
    snapshot = {
        'report_type': 'prototype_preflight', 'schema_version': 2,
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'revision': design['revision'], 'board': str(design['board'].relative_to(ROOT)),
        'schematic': str(design['schematic'].relative_to(ROOT)), 'kicad_version': version,
        'status': 'BLOCKED' if blockers else 'REQUIRES_OWNER_ORDER_APPROVAL',
        'scope': 'Design-file checks for a personal prototype. An order is not a validated product; '
                 'nothing here is a bench or RF result. Order-form checks and first-board '
                 'tests stay listed as open.',
        'schematic_parity': 'Fresh CLI XML compared to candidate references, values, footprints and numbered pad nets.',
        'design_fingerprint': fingerprint, 'fingerprint_schema': 1,
        'review_requirements_sha256': canonical_hash(requirements),
        'review_records_sha256': canonical_hash(reviews),
        'input_sha256': hashes, 'counts': counts, 'blockers': blockers,
        'engineering_items': engineering,
        'engineering_stage_policy': 'Only unresolved prototype_release items block this prototype gate. '
                                    'Missing stage means prototype_release. Later stages are NOT approved.',
        'deferred_engineering_items': deferred_items(engineering),
        'prototype_only': True, 'hardware_validated': False, 'product_release_approved': False,
        'erc': reports['erc'], 'candidate_drc': reports['drc'],
        'erc_native_exclusions': exclusions,
        'artifact_audit': artifact, 'route_screens': routes,
    }
    if args.output:
        args.output.write_text(json.dumps(snapshot, indent=2) + '\n')
    print(snapshot['status'])
    print('Design fingerprint: ' + fingerprint)
    for blocker in blockers:
        print(' - ' + blocker)
    for item in deferred_items(engineering):
        print(f" - DEFERRED ({item['stage']}): {item['id']} [{item['status']}]")
    print('No fabrication files generated; no order placed. Prototype checks are not product validation.')
    return 2 if blockers else 0


if __name__ == '__main__':
    raise SystemExit(main())
