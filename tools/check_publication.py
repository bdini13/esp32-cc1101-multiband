#!/usr/bin/env python3
"""Check publishable files and fingerprint-bound current evidence, not release.

Includes uncommitted, non-ignored files. The preflight report must match the
current files, and its status must agree with its blocker list.
Run a fresh preflight first, after any change to docs, images or design files.
"""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

import preflight as p

ROOT = Path(__file__).resolve().parents[1]


def publication_files(root):
    output = subprocess.check_output(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=root)
    return sorted(set(name for name in output.decode().split('\0') if name))


def check_links(root, names):
    problems, published = [], set(names)
    for name in names:
        path = root / name
        if not path.exists():
            problems.append('Publishable path missing in worktree: ' + name)
            continue
        try:
            path.resolve().relative_to(root.resolve())
        except ValueError:
            problems.append('External symlink is not publishable: ' + name)
            continue
        if any(part in {'.pio', '__pycache__', 'tmp', 'logs', 'checkpoints', 'fabrication', 'gerbers'}
               for part in Path(name).parts):
            problems.append('Local-only content tracked: ' + name)
        if path.suffix in {'.kicad_prl', '.pem', '.key'} or path.name.startswith('.env'):
            problems.append('Private/editor-state file publishable: ' + name)
        if path.suffix != '.md' or not path.is_file():
            continue
        content = path.read_text()
        targets = re.findall(r'\]\(([^)]+)\)', content)
        targets += re.findall(r'(?:src|href)="([^"]+)"', content)
        for target in targets:
            target = target.strip()
            if target.startswith(('https://', 'http://', '#', 'mailto:')):
                continue
            # Markdown angle-bracket destinations may contain spaces.
            if target.startswith('<') and '>' in target:
                target = target[1:target.index('>')]
            else:
                target = re.split(r'\s+["\']', target, maxsplit=1)[0]
            target = unquote(target.split('#')[0])
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            try:
                relative = str(resolved.relative_to(root.resolve()))
            except ValueError:
                problems.append(f'Non-repository link in {name}: {target}')
                continue
            if not resolved.exists():
                problems.append(f'Broken local link in {name}: {target}')
            elif relative not in published and not any(item.startswith(relative + '/') for item in published):
                problems.append(f'Link points to ignored/unpublished content in {name}: {target}')
    return problems


def current_evidence(root, metadata, report_path):
    design = p.load_design(root, metadata)
    ledger = p.load_engineering(design['engineering'])
    reviews = json.loads(design['reviews'].read_text())
    requirements = p.review_requirements(reviews['reviews'])
    hashes = p.input_hashes(root, design, ledger, report_path)
    fingerprint = p.design_fingerprint(design['revision'], hashes, requirements)
    report = json.loads(report_path.read_text())
    expected = {
        'report_type': 'prototype_preflight', 'schema_version': 2,
        'revision': design['revision'], 'board': str(design['board'].relative_to(root)),
        'schematic': str(design['schematic'].relative_to(root)), 'fingerprint_schema': 1,
        'design_fingerprint': fingerprint, 'input_sha256': hashes,
        'review_requirements_sha256': p.canonical_hash(requirements),
        'review_records_sha256': p.canonical_hash(reviews),
    }
    for key, value in expected.items():
        if report.get(key) != value:
            raise ValueError('Current preflight missing/stale/mismatched field: ' + key)
    if (report.get('status'), bool(report.get('blockers'))) not in {
            ('BLOCKED', True), ('REQUIRES_OWNER_ORDER_APPROVAL', False)}:
        raise ValueError('Preflight must be BLOCKED with blockers, or clear with none')
    # A clean CAD check can be published without implying RF/bench readiness.
    for key in ('artifact_audit', 'route_screens'):
        checks = report[key]['checks']
        if not checks or any(check.get('pass') is not True for check in checks):
            raise ValueError('Current embedded evidence failed: ' + key)
    if any(sheet['violations'] for sheet in report['erc']['sheets']):
        raise ValueError('Current embedded ERC has unexcluded violations')
    drc = report['candidate_drc']
    if drc['violations'] or drc['unconnected_items'] or drc['schematic_parity']:
        raise ValueError('Current embedded DRC/parity is not clean')
    with (root / 'hardware/bom.csv').open(newline='') as stream:
        bom = list(csv.DictReader(stream))
    counts, blockers = p.evaluate(
        report['erc'], drc, bom, reviews['reviews'], report['artifact_audit'], report['route_screens'],
        fingerprint=fingerprint, revision=design['revision'], review_revision=reviews.get('revision'),
        engineering=ledger)
    if any(report['counts'].get(key) != value for key, value in counts.items()):
        raise ValueError('Current preflight count/evidence inconsistency')
    if not set(blockers) <= set(report['blockers']):
        raise ValueError('Current preflight conceals release blockers')
    if counts['populated_positions_without_exact_part']:
        raise ValueError('Populated BOM row lacks exact part')
    # Opening the project must show the board that was checked.
    mirror = design['schematic'].with_suffix('.kicad_pcb')
    if not mirror.is_file() or mirror.read_bytes() != design['board'].read_bytes():
        raise ValueError('The KiCad project does not open the board named in the metadata')
    return design, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, default=ROOT / 'hardware/design-revision.json')
    parser.add_argument('--preflight', type=Path, help='Default: reports/preflight-<revision>.json')
    args = parser.parse_args(argv)
    try:
        design = p.load_design(ROOT, args.metadata)
        report_path = args.preflight or ROOT / 'reports' / ('preflight-' + design['revision'] + '.json')
        names = publication_files(ROOT)
        problems = check_links(ROOT, names)
        try:
            _, report = current_evidence(ROOT, args.metadata, report_path)
        except (ValueError, KeyError, OSError) as error:
            problems.append(str(error))
        if problems:
            raise ValueError('\n'.join(problems))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print('Publication checks failed:\n' + str(error), file=sys.stderr)
        return 1
    print(f'PASS: {len(names)} publishable files; links and fingerprint-bound {design["revision"]} evidence checked.')
    print(f'Preflight status: {report["status"]}. This is not a secret scan, licence opinion or order approval.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
