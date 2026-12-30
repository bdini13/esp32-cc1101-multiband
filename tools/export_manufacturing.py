#!/usr/bin/env python3
"""Export files for five fully assembled personal boards, never place an order.

Manufacturing mode ALWAYS runs a fresh preflight. Failed checks, a missing or
stale owner sign-off, changed sources, or missing outputs fail closed. There
is no force option and no option to trust an old report. --review is separate:
only visibly marked assembly SVGs and a non-production position CSV, never
Gerbers, drills, BOM, or a production CPL. All destinations must be NEW paths
under fabrication/; --review may instead use output/.

CLI flags were checked against local KiCad 10.0.6 `pcb export
{svg,pos,gerbers,drill} --help`. No refill or origin shifting is performed.
Besides native files, a JLCPCB upload set is written: gerber zip, BOM with LCSC
part numbers and placement list with the per-part rotation offsets recorded in
the sourcing file. This script uses only Python's standard library.
"""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import preflight as p
from apply_erc_exclusions import children, one, sexpr

ROOT = Path(__file__).resolve().parents[1]
QUANTITY = 5
KICAD_VERSION = '10.0.6'
COMMISSIONING = 'docs/ordering.md'
COMMISSIONING_BY_REVISION = {'A7': COMMISSIONING}
SOURCING = 'hardware/sourcing-jlcpcb.csv'
GERBER_LAYERS = ('F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu', 'F.Paste', 'B.Paste',
                 'F.Silkscreen', 'B.Silkscreen', 'F.Mask', 'B.Mask', 'Edge.Cuts')
POSITION_FIELDS = ('Reference', 'Value', 'MPN', 'Footprint', 'PosX_mm', 'PosY_mm',
                   'Rotation_deg', 'Side', 'Mount', 'Assembly note')


def run(command):
    result = subprocess.run([str(arg) for arg in command], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Command failed: ' + ' '.join(map(str, command)) + '\n' +
                           result.stdout + result.stderr)
    return result.stdout.strip()


def state(metadata):
    """Reload metadata too: changing the current board/revision invalidates export."""
    design = p.load_design(ROOT, metadata)
    ledger = p.load_engineering(design['engineering'])
    reviews = json.loads(design['reviews'].read_text())
    requirements = p.review_requirements(reviews['reviews'])
    hashes = p.input_hashes(ROOT, design, ledger)
    return design, {
        'revision': design['revision'],
        'board': str(design['board'].relative_to(ROOT)),
        'schematic': str(design['schematic'].relative_to(ROOT)),
        'fingerprint_schema': 1,
        'design_fingerprint': p.design_fingerprint(design['revision'], hashes, requirements),
        'input_sha256': hashes,
        'review_requirements_sha256': p.canonical_hash(requirements),
        'review_records_sha256': p.canonical_hash(reviews),
    }


def fresh_preflight(args, destination, expected):
    command = [sys.executable, ROOT / 'tools/preflight.py', '--metadata', args.metadata,
               '--kicad-cli', args.kicad_cli, '--kicad-python', args.kicad_python,
               '--output', destination]
    result = subprocess.run([str(arg) for arg in command], cwd=ROOT,
                            capture_output=True, text=True)
    if not destination.is_file():
        raise RuntimeError('Fresh preflight did not produce a report.\n' + result.stdout + result.stderr)
    report = json.loads(destination.read_text())
    if (result.returncode != 0 or report.get('report_type') != 'prototype_preflight'
            or report.get('schema_version') != 2
            or report.get('status') != 'REQUIRES_OWNER_ORDER_APPROVAL'
            or report.get('blockers') != []):
        raise ValueError('Manufacturing export BLOCKED by fresh preflight.\n' +
                         '\n'.join(str(item) for item in report.get('blockers', [])) +
                         '\n' + result.stdout + result.stderr)
    for key, value in expected.items():
        if report.get(key) != value:
            raise ValueError('Fresh preflight/source mismatch: ' + key)
    if report.get('kicad_version') != KICAD_VERSION:
        raise ValueError('Preflight used an unreviewed KiCad version')
    # Recheck release declarations, not just a status string in the new report.
    design = p.load_design(ROOT, args.metadata)
    reviews = json.loads(design['reviews'].read_text())
    _, blockers = p.evaluate(
        report['erc'], report['candidate_drc'], [], reviews['reviews'],
        report['artifact_audit'], report['route_screens'],
        fingerprint=expected['design_fingerprint'], revision=expected['revision'],
        review_revision=reviews.get('revision'), engineering=p.load_engineering(design['engineering']))
    if blockers:
        raise ValueError('Manufacturing export BLOCKED by inconsistent preflight evidence.\n' +
                         '\n'.join(blockers))
    return report


def pad_centre(footprint):
    """Board-space middle of the soldered pads: where JLCPCB expects a part."""
    fx, fy, *turn = (float(value) for value in one(footprint, 'at')[1:4])
    angle = math.radians(turn[0] if turn else 0)
    xs, ys = [], []
    for pad in children(footprint, 'pad'):
        layers = one(pad, 'layers')[1:]
        if pad[2] == 'np_thru_hole' or not any(layer.endswith('.Cu') for layer in layers):
            continue
        x, y, *turn = (float(value) for value in one(pad, 'at')[1:4])
        px = fx + x * math.cos(angle) + y * math.sin(angle)
        py = fy - x * math.sin(angle) + y * math.cos(angle)
        width, height = (float(value) / 2 for value in one(pad, 'size')[1:3])
        own = math.radians(turn[0] if turn else 0)  # Pad angles are absolute.
        half_x = abs(width * math.cos(own)) + abs(height * math.sin(own))
        half_y = abs(width * math.sin(own)) + abs(height * math.cos(own))
        xs += [px - half_x, px + half_x]
        ys += [py - half_y, py + half_y]
    if not xs:
        return Decimal(str(fx)), Decimal(str(fy))
    return tuple(Decimal(str(round((min(v) + max(v)) / 2, 4))) for v in (xs, ys))


def board_parts(board):
    tree = sexpr(board.read_text())
    if tree[0] != 'kicad_pcb':
        raise ValueError('Not a KiCad board')
    copper = [layer[1] for layer in one(tree, 'layers')[1:]
              if isinstance(layer, list) and len(layer) > 1 and layer[1].endswith('.Cu')]
    if copper != ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu']:
        raise ValueError('Exporter requires the reviewed four-layer stack order')
    parts = {}
    for footprint in children(tree, 'footprint'):
        properties = {node[1]: node[2] for node in children(footprint, 'property')}
        ref = properties.get('Reference', '')
        if not ref or ref in parts:
            raise ValueError('Missing/duplicate board reference: ' + ref)
        layer = one(footprint, 'layer')[1]
        if layer not in {'F.Cu', 'B.Cu'}:
            raise ValueError('Unexpected footprint side: ' + ref)
        attributes = {value for node in children(footprint, 'attr') for value in node[1:]}
        location = one(footprint, 'at')
        parts[ref] = {'footprint': footprint[1], 'value': properties.get('Value', ''),
                      'side': 'top' if layer == 'F.Cu' else 'bottom', 'attr': attributes,
                      'x': Decimal(location[1]), 'y': Decimal(location[2]),
                      'angle': Decimal(location[3] if len(location) > 3 else 0),
                      'centre': pad_centre(footprint)}
    return parts


def csv_rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def population(parts):
    """One BOM row per physical ref; zero-quantity features are never purchased."""
    rows = csv_rows(ROOT / 'hardware/bom.csv')
    by_ref, populated = {}, {}
    for row in rows:
        ref = row['Reference'].strip()
        if not ref or ref in by_ref or ref not in parts:
            raise ValueError('Missing/duplicate/unmatched BOM reference: ' + ref)
        by_ref[ref] = row
        qty = int(row['Qty per board'])
        if qty not in (0, 1) or int(row['Qty for five']) != qty * QUANTITY:
            raise ValueError('BOM quantities inconsistent: ' + ref)
        if row['DNP'] not in {'yes', 'no'}:
            raise ValueError('BOM DNP value invalid: ' + ref)
        part = parts[ref]
        # pcbnew FootprintLoad may retain the exact leaf but no library nickname.
        if (part['footprint'] not in {row['Footprint'], row['Footprint'].split(':')[-1]}
                or row['Value'] != part['value']):
            raise ValueError('BOM/board footprint or value mismatch: ' + ref)
        if (row['DNP'] == 'yes') != ('dnp' in part['attr']):
            raise ValueError('BOM/board DNP mismatch: ' + ref)
        if qty:
            if (row['DNP'] != 'no' or not row['Proposed part'].strip()
                    or {'exclude_from_bom', 'exclude_from_pos_files'} & part['attr']):
                raise ValueError('Populated part excluded or lacks exact MPN: ' + ref)
            if len({'smd', 'through_hole'} & part['attr']) != 1:
                raise ValueError('Ambiguous mounting type: ' + ref)
            populated[ref] = row
        elif row['DNP'] == 'no' and row['Status'] != 'PCB_FEATURE_NO_PURCHASE':
            raise ValueError('Zero quantity must be DNP or a bare PCB feature: ' + ref)
    # Mounting holes can be outside schematic/BOM, but not purchased parts.
    for ref, part in parts.items():
        if ref not in by_ref and not {'exclude_from_bom', 'exclude_from_pos_files'} <= part['attr']:
            raise ValueError('Board part missing from BOM: ' + ref)
    if not {'R79', 'C77', 'C78'} <= set(populated):
        raise ValueError('R79, C77 and C78 must be fitted: they keep plug-in ringing below the 5.8 V chip limit')
    if 'R78' not in populated or 'J4' in by_ref or any('Jumper' in row['Footprint'] for row in rows):
        raise ValueError('R78 power link must be fitted: boards ship ready to run, without a jumper')
    if not populated:
        raise ValueError('Empty assembly population')
    return populated


def positions(args, design, parts, populated, temporary):
    native = temporary / 'native-positions.csv'
    run([args.kicad_cli, 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm',
         '--side', 'both', '--exclude-dnp', '--output', native, design['board']])
    native_rows, result = {}, []
    for row in csv_rows(native):
        ref = row['Ref']
        if ref in native_rows or ref not in parts:
            raise ValueError('Unexpected/duplicate native position: ' + ref)
        native_rows[ref] = row
        part = parts[ref]
        if 'dnp' in part['attr'] or 'exclude_from_pos_files' in part['attr']:
            raise ValueError('Native exporter included excluded position: ' + ref)
        if row['Side'] != part['side'] or row['Package'] != part['footprint'].split(':')[-1]:
            raise ValueError('Native position side/package mismatch: ' + ref)
        for field in ('PosX', 'PosY', 'Rot'):
            if not Decimal(row[field]).is_finite():
                raise ValueError('Non-finite native position: ' + ref)
        # Native absolute-origin CSV is X right, Y up. No bottom X negation.
        if (abs(Decimal(row['PosX']) - part['x']) > Decimal('0.000001')
                or abs(Decimal(row['PosY']) + part['y']) > Decimal('0.000001')):
            raise ValueError('Native position origin mismatch: ' + ref)
        # hardware/audit_design.py checks the angles stored in the board file.
        if (Decimal(row['Rot']) - part['angle']) % 360:
            raise ValueError('Native position angle mismatch: ' + ref)
    for ref, bom in sorted(populated.items()):
        if ref not in native_rows:
            raise ValueError('Missing populated placement: ' + ref)
        row, part = native_rows[ref], parts[ref]
        result.append(dict(zip(POSITION_FIELDS, [ref, bom['Value'], bom['Proposed part'],
            bom['Footprint'], row['PosX'], row['PosY'], row['Rot'], row['Side'],
            'SMD' if 'smd' in part['attr'] else 'THT',
            bom['Notes']])))
    return result


def write_csv(path, fields, rows, warning=None):
    with path.open('w', newline='') as stream:
        if warning:
            stream.write('# ' + warning + '\n')
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def write_bom(directory, populated):
    grouped = {}
    for ref, row in populated.items():
        key = (row['Proposed part'], row['Value'], row['Footprint'])
        grouped.setdefault(key, []).append(ref)
    rows = [{'References': ' '.join(sorted(refs)), 'MPN': mpn, 'Value': value,
             'Footprint': footprint, 'Qty per board': len(refs),
             'Qty for five': len(refs) * QUANTITY}
            for (mpn, value, footprint), refs in sorted(grouped.items())]
    write_csv(directory / 'bom-five-boards.csv',
              ('References', 'MPN', 'Value', 'Footprint', 'Qty per board', 'Qty for five'), rows)


def sourcing(populated):
    """Return one assembler catalogue row per fitted reference, or refuse."""
    by_ref = {}
    for row in csv_rows(ROOT / SOURCING):
        refs = [ref.strip() for ref in row['Designator'].split(',')]
        if not re.fullmatch(r'C[0-9]+', row['LCSC Part #']) or int(row['Qty per board']) != len(refs):
            raise ValueError('Sourcing row lacks a catalogue number or has a wrong quantity: ' + row['Designator'])
        for ref in refs:
            if ref in by_ref or ref not in populated:
                raise ValueError('Duplicate or unfitted sourcing reference: ' + ref)
            bom = populated[ref]
            if (row['BOM MPN'] != bom['Proposed part']
                    or row['Footprint'] != bom['Footprint'].split(':')[-1]):
                raise ValueError('Sourcing row disagrees with the BOM: ' + ref)
            by_ref[ref] = row
    if set(by_ref) != set(populated):
        raise ValueError('Fitted parts missing from sourcing file: ' + ', '.join(sorted(set(populated) - set(by_ref))))
    return by_ref


def jlc_rotation(native, side, offset):
    """Native KiCad angle to JLCPCB's, 0 to 360: bottom angles mirror about the Y axis."""
    angle = Decimal(native)
    if side == 'bottom':
        angle = Decimal(180) - angle
    return (angle + Decimal(offset) + 360) % 360


def write_jlcpcb(directory, populated, placed, parts):
    """JLCPCB upload set: gerber/drill zip, BOM and placement list."""
    by_ref = sourcing(populated)
    rows = {}
    for ref, row in by_ref.items():
        rows.setdefault(row['LCSC Part #'], {'Comment': row['Order MPN'], 'Footprint': row['Footprint'],
                                              'JLCPCB Part #': row['LCSC Part #'], 'refs': []})['refs'].append(ref)
    write_csv(directory / 'jlcpcb-bom.csv', ('Comment', 'Designator', 'Footprint', 'JLCPCB Part #'),
              [{**row, 'Designator': ','.join(sorted(row['refs']))} for row in rows.values()])
    write_csv(directory / 'jlcpcb-cpl.csv', ('Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'),
              [{'Designator': row['Reference'], 'Mid X': f"{parts[row['Reference']]['centre'][0]}mm",
                'Mid Y': f"{-parts[row['Reference']]['centre'][1]}mm",
                'Layer': row['Side'].capitalize(),
                'Rotation': format(jlc_rotation(row['Rotation_deg'], row['Side'],
                                                by_ref[row['Reference']]['JLC rotation offset']).normalize(), 'f')}
               for row in placed])
    with zipfile.ZipFile(directory / 'jlcpcb-gerbers.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted([*(directory / 'gerbers').glob('*.gbr'), *(directory / 'drill').glob('*.drl')]):
            archive.write(path, path.name)


def label_svg(path, title):
    """Expose off-board geometry, then place a banner above its safety margin.

    KiCad's board-area-only viewBox clips the antenna connector and fab labels
    even though their SVG paths still exist. Reserve 10% of the longer side all
    round (about 9 mm), plus a separate banner and gap above that area.
    Keep every native geometry coordinate/transform and the physical scale.
    """
    tree = ET.parse(path)
    svg = tree.getroot()
    namespace = 'http://www.w3.org/2000/svg'
    if svg.tag != '{' + namespace + '}svg':
        raise ValueError('Expected a native SVG assembly drawing')
    ET.register_namespace('', namespace)
    x, y, width, height = map(float, svg.attrib['viewBox'].split())
    if not all(Decimal(str(v)).is_finite() for v in (x, y, width, height)) or min(width, height) <= 0:
        raise ValueError('Invalid assembly SVG viewBox')
    margin, gap = max(width, height) * 0.10, width * 0.01
    expanded_width = width + 2 * margin
    banner = expanded_width * 0.085
    expanded_height = height + 2 * margin + banner + gap
    left, top = x - margin, y - margin - banner - gap
    svg.set('viewBox', f'{left:.12g} {top:.12g} {expanded_width:.12g} {expanded_height:.12g}')
    # Both physical dimensions must grow with the viewBox: no content rescaling.
    for dimension, original, expanded in (('width', width, expanded_width),
                                          ('height', height, expanded_height)):
        match = re.fullmatch(r'([0-9.]+)(mm|cm|in|px)?', svg.get(dimension, ''))
        if not match or float(match[1]) <= 0:
            raise ValueError('Assembly SVG needs a positive physical ' + dimension)
        svg.set(dimension, f'{float(match[1]) * expanded / original:.12g}{match[2] or ""}')
    group = ET.SubElement(svg, '{' + namespace + '}g', {'id': 'assembly-release-notice'})
    ET.SubElement(group, '{' + namespace + '}rect',
                  {'x': str(left), 'y': str(top), 'width': str(expanded_width),
                   'height': str(banner), 'fill': '#fff4e5', 'stroke': '#a00000',
                   'stroke-width': str(expanded_width * 0.001)})
    for offset, text in ((0.38, title), (0.78, 'Fit every listed part on both sides; nothing ships loose.')):
        ET.SubElement(group, '{' + namespace + '}text',
                      {'x': str(left + expanded_width * 0.015), 'y': str(top + banner * offset),
                       'fill': '#8b0000', 'font-family': 'sans-serif',
                       'font-size': str(expanded_width * 0.02)}).text = text
    tree.write(path, encoding='utf-8', xml_declaration=True)


def assembly_references(path, board, side, parts, populated):
    """Fill missing TOP reference labels only, without editing native geometry.

    The board outline begins at absolute PCB (0,0), and the native top
    plot is unmirrored at one SVG unit/mm. Reject a different origin/scale or
    missing bottom label instead of guessing its mirrored coordinate mapping.
    """
    tree = ET.parse(path)
    svg = tree.getroot()
    namespace = 'http://www.w3.org/2000/svg'
    if svg.tag != '{' + namespace + '}svg':
        raise ValueError('Expected native SVG for assembly references')
    wanted = {ref for ref in populated if parts[ref]['side'] == ('top' if side == 'front' else 'bottom')}

    def represented():
        return {node.text.strip() for node in svg.iter()
                if node.tag in {'{' + namespace + '}text', '{' + namespace + '}desc'} and node.text}

    missing = sorted(wanted - represented())
    if missing and side != 'front':
        raise ValueError('Missing bottom assembly references require reviewed coordinate mapping: ' + ', '.join(missing))
    if missing:
        outline = []
        for node in sexpr(board.read_text())[1:]:
            if not isinstance(node, list) or not children(node, 'layer'):
                continue
            if one(node, 'layer')[1] != 'Edge.Cuts':
                continue
            if node[0] != 'gr_line':
                raise ValueError('Unexpected outline for assembly reference mapping')
            ends = [tuple(Decimal(value) for value in one(node, key)[1:3]) for key in ('start', 'end')]
            outline.append(frozenset(ends))
        # hardware/audit_design.py checks the size; here it only has to be a rectangle from (0,0).
        points = {point for edge in outline for point in edge} or {(0, 0)}
        wide, tall = (max(point[axis] for point in points) for axis in (0, 1))
        corners = [(0, 0), (wide, 0), (wide, tall), (0, tall)]
        rectangle = {frozenset(pair) for pair in zip(corners, corners[1:] + corners[:1])}
        box = [Decimal(value) for value in svg.attrib['viewBox'].split()]
        if (len(outline) != 4 or set(outline) != rectangle or len(box) != 4
                or box[:2] != [0, 0] or svg.get('transform')
                or any(not value.is_finite() for value in box)
                or abs(box[2] - wide) > Decimal('0.02') or abs(box[3] - tall) > Decimal('0.02')):
            raise ValueError('Unknown native top SVG/board origin; cannot place assembly references')
        for dimension, size in (('width', box[2]), ('height', box[3])):
            physical = re.fullmatch(r'([0-9.]+)mm', svg.get(dimension, ''))
            if not physical or abs(Decimal(physical[1]) - size) > Decimal('0.000001'):
                raise ValueError('Unknown native top SVG physical scale')
        ET.register_namespace('', namespace)
        group = ET.SubElement(svg, '{' + namespace + '}g', {'id': 'assembly-reference-overlays'})
        for ref in missing:
            part = parts[ref]
            ET.SubElement(group, '{' + namespace + '}text', {
                'data-reference': ref, 'x': str(part['x']), 'y': str(part['y']),
                'font-family': 'sans-serif', 'font-size': '0.8', 'fill': '#000000',
                'stroke': '#ffffff', 'stroke-width': '0.08', 'paint-order': 'stroke',
                'text-anchor': 'middle', 'dominant-baseline': 'central',
            }).text = ref
        tree.write(path, encoding='utf-8', xml_declaration=True)
    unrepresented = sorted(wanted - represented())
    if unrepresented:
        raise ValueError('Fitted assembly references are missing: ' + ', '.join(unrepresented))
    return {'fitted_references': sorted(wanted), 'added_reference_labels': missing,
            'unrepresented_references': unrepresented}


def drawings(args, design, directory):
    parts = board_parts(design['board'])
    populated = population(parts)
    coverage = {}
    for side, layers, mirror in [('front', 'F.Fab,F.Silkscreen,Edge.Cuts', []),
                                 ('back', 'B.Fab,B.Silkscreen,Edge.Cuts', ['--mirror'])]:
        path = directory / f'assembly-{side}.svg'
        run([args.kicad_cli, 'pcb', 'export', 'svg', '--mode-single', '--layers', layers,
             '--page-size-mode', '2', '--exclude-drawing-sheet', '--black-and-white',
             '--crossout-DNP-footprints-on-fab-layers', '--output', path, *mirror, design['board']])
        coverage[side] = assembly_references(path, design['board'], side, parts, populated)
        label_svg(path, f'{"NOT_FOR_ORDER" if args.review else "OWNER ORDER APPROVAL REQUIRED"}'
                  f' - {design["revision"]} {side} view' + (' (mirrored)' if mirror else ''))
    return coverage


def fabrication(args, design, directory):
    gerbers, drills = directory / 'gerbers', directory / 'drill'
    gerbers.mkdir()
    drills.mkdir()
    run([args.kicad_cli, 'pcb', 'export', 'gerbers', '--layers', ','.join(GERBER_LAYERS),
         '--precision', '6', '--no-protel-ext', '--subtract-soldermask',
         '--output', str(gerbers) + '/', design['board']])
    for layer in GERBER_LAYERS:
        suffix = '-' + layer.replace('.', '_') + '.gbr'
        if not any(path.name.endswith(suffix) and path.stat().st_size for path in gerbers.iterdir()):
            raise ValueError('Missing exported Gerber layer: ' + layer)
    run([args.kicad_cli, 'pcb', 'export', 'drill', '--format', 'excellon',
         '--drill-origin', 'absolute', '--excellon-zeros-format', 'decimal',
         '--excellon-oval-format', 'route', '--excellon-units', 'mm',
         '--excellon-separate-th', '--generate-map', '--map-format', 'svg',
         '--generate-report', '--report-path', drills / 'drill-report.txt',
         '--output', str(drills) + '/', design['board']])
    for suffix in ('-PTH.drl', '-NPTH.drl'):
        if not any(path.name.endswith(suffix) and path.stat().st_size for path in drills.iterdir()):
            raise ValueError('Missing exported drill file: ' + suffix)
    if not (drills / 'drill-report.txt').is_file() or not list(drills.glob('*.svg')):
        raise ValueError('Missing drill report/map')


def output_path(value, review=False):
    destination = value.resolve()
    allowed = ['fabrication', 'output'] if review else ['fabrication']
    bases = [(ROOT / name).resolve() for name in allowed]
    for base in bases:
        base.relative_to(ROOT.resolve())  # Reject an external output-root symlink.
    if not any(destination != base and base in destination.parents for base in bases):
        raise ValueError('Output must be a NEW subdirectory of repository ' + ' or '.join(allowed) + '/')
    if destination.exists() or value.is_symlink():
        raise ValueError('Refusing to overwrite an existing output')
    return destination


def export(args):
    args.metadata = args.metadata.resolve()
    destination = output_path(args.output, args.review)
    design, initial = state(args.metadata)
    engineering = p.load_engineering(design['engineering'])
    if run([args.kicad_cli, 'version']) != KICAD_VERSION:
        raise ValueError('Exporter flags reviewed only for KiCad ' + KICAD_VERSION)
    if design['revision'] not in COMMISSIONING_BY_REVISION:
        raise ValueError('No commissioning/assembly release instructions for this revision')
    commissioning = COMMISSIONING_BY_REVISION[design['revision']]
    # Check before creating a destination; no pre-existing export is required.
    with tempfile.TemporaryDirectory(prefix='cc1101-export-checks-') as scratch:
        scratch = Path(scratch)
        report = None
        if not args.review:
            report = fresh_preflight(args, scratch / 'preflight.json', initial)
        if state(args.metadata)[1] != initial:
            raise ValueError('Design/review records changed during preflight')
        parts = board_parts(design['board'])
        populated = population(parts)
        placed = positions(args, design, parts, populated, scratch)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.cc1101-export-', dir=destination.parent) as staging:
            staged = Path(staging) / 'package'
            staged.mkdir()
            coverage = drawings(args, design, staged)
            write_csv(staged / ('NOT_FOR_ORDER-positions.csv' if args.review else 'cpl-native-kicad.csv'),
                      POSITION_FIELDS, placed,
                      'NOT_FOR_ORDER. Review only. Not an assembler import file.' if args.review else None)
            if not args.review:
                fabrication(args, design, staged)
                write_bom(staged, populated)
                write_jlcpcb(staged, populated, placed, parts)
                (staged / 'preflight.json').write_text(json.dumps(report, indent=2) + '\n')
                shutil.copyfile(ROOT / commissioning, staged / 'commissioning.md')
            status = 'NOT_FOR_ORDER' if args.review else 'REQUIRES_OWNER_ORDER_APPROVAL'
            (staged / 'README.txt').write_text(
                f'{status}\nRevision {design["revision"]}. {QUANTITY} fully assembled prototype boards, personal use.\n'
                f'Design fingerprint: {initial["design_fingerprint"]}\n\n'
                'This export does not place an order. No board has been built or tested yet.\n'
                + ('This review package contains no Gerbers/drills or purchase BOM.\n' if args.review else
                   'JLCPCB upload: jlcpcb-gerbers.zip, then jlcpcb-bom.csv and jlcpcb-cpl.csv.\n'
                   'Other assemblers: use gerbers/, drill/, bom-five-boards.csv and cpl-native-kicad.csv.\n') +
                'Native positions use mm, absolute board origin, X right and Y up. Bottom X is NOT\n'
                'negated and native rotations are NOT vendor-converted; jlcpcb-cpl.csv is converted.\n'
                'Assembly back SVG is mirrored for an underside view, not for fabrication.\n'
                'Assemble every listed part on both sides, including the through-hole SMA (J2).\n'
                'No jumpers, no USB-chip programming and no loose parts.\n'
                'Quantities exclude spares, DNP parts and bare PCB features.\n'
                + ('' if args.review else 'See commissioning.md for order settings and first power-up.\n') +
                '\nCHECK ON THE ORDER FORM:\n' +
                ''.join(f"- {item['id']}: {item['summary']}\n" for item in p.deferred_items(engineering)
                        if item['stage'] == 'order_checklist') +
                '\nOPEN until boards are measured (not approved or validated):\n' +
                ''.join(f"- {item['id']} ({item['stage']}, {item['status']}): {item['summary']}\n"
                        for item in p.deferred_items(engineering) if item['stage'] != 'order_checklist'))
            if state(args.metadata)[1] != initial:
                raise ValueError('Design/review records changed during export; no package published')
            manifest = {'report_type': 'prototype_export', 'schema_version': 1,
                        'generated_utc': datetime.now(timezone.utc).isoformat(),
                        'status': status, 'review_only': args.review, 'quantity': QUANTITY,
                        'prototype_only': True, 'hardware_validated': False, 'product_release_approved': False,
                        'engineering_items': engineering,
                        'deferred_engineering_items': p.deferred_items(engineering),
                        **initial, 'kicad_version': KICAD_VERSION,
                        'populated_positions_per_board': len(placed),
                        'bottom_populated_references': sorted(row['Reference'] for row in placed
                                                             if row['Side'] == 'bottom'),
                        'assembly_reference_coverage': coverage,
                        'files_sha256': {str(path.relative_to(staged)): hashlib.sha256(path.read_bytes()).hexdigest()
                                         for path in sorted(staged.rglob('*')) if path.is_file()}}
            (staged / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
            if destination.exists():
                raise ValueError('Output appeared during export; refusing overwrite')
            staged.rename(destination)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--kicad-cli', default='kicad-cli')
    parser.add_argument('--kicad-python', help='Python executable with pcbnew; required outside --review')
    parser.add_argument('--metadata', type=Path, default=ROOT / 'hardware/design-revision.json')
    parser.add_argument('--output', required=True, type=Path,
                        help='NEW directory under fabrication/, or output/ for --review only')
    parser.add_argument('--review', action='store_true', help='NOT_FOR_ORDER SVG/positions only, no release assertion')
    args = parser.parse_args(argv)
    if not args.review and not args.kicad_python:
        parser.error('--kicad-python is required for fresh manufacturing preflight')
    try:
        destination = export(args)
    except (ValueError, KeyError, OSError, RuntimeError, ET.ParseError) as error:
        print('Export refused: ' + str(error), file=sys.stderr)
        return 2
    print(('NOT_FOR_ORDER review' if args.review else 'Prototype handoff awaiting owner order approval') +
          ': ' + str(destination))
    print('No order placed. No product validation implied.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
