#!/usr/bin/env python3
"""Apply exactly one manufacturer-required ST-to-GND ERC exception.

Run after regenerating schematic UUIDs. This leaves the real open_collector
symbol type and global ERC rules untouched. It refuses unrelated exclusions,
unrelated current violations, stale UUIDs, changed wiring, and unreviewed
KiCad serialization versions. It re-exports XML and reruns native ERC itself.

Rationale: TI LM66100 SLVSEZ8A section 5 (pin 5 ST) allows GND when unused:
https://www.ti.com/lit/ds/symlink/lm66100.pdf
Format sources, reviewed at exact installed KiCad 10.0.6 tag:
https://gitlab.com/kicad/code/kicad/-/raw/10.0.6/eeschema/sch_marker.cpp
https://gitlab.com/kicad/code/kicad/-/raw/10.0.6/eeschema/erc/erc_settings.cpp
https://gitlab.com/kicad/code/kicad/-/raw/10.0.6/include/base_units.h
"""
import argparse
import copy
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
COMMENT = ('A4-LM66100-ST-GND: U10.5 unused open-drain ST intentionally tied to '
           'GND per TI LM66100 SLVSEZ8A section 5. Only U10.5/PWR1.1 is excluded. '
           'https://www.ti.com/lit/ds/symlink/lm66100.pdf')


def sexpr(text):
    stack, roots = [], []
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
        if token == '(':
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ')':
            if not stack:
                raise ValueError('Unbalanced schematic')
            stack.pop()
        else:
            if not stack:
                raise ValueError('Unexpected schematic token')
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    if stack or len(roots) != 1:
        raise ValueError('Invalid schematic structure')
    return roots[0]


def children(node, key):
    return [child for child in node if isinstance(child, list) and child and child[0] == key]


def one(node, key):
    matches = children(node, key)
    if len(matches) != 1:
        raise ValueError('Expected exactly one ' + key)
    return matches[0]


def pin_geometry(schematic, ref, number):
    matches = [s for s in children(schematic, 'symbol')
               if any(prop[1:3] == ['Reference', ref] for prop in children(s, 'property'))]
    if len(matches) != 1:
        raise ValueError('Missing/ambiguous schematic reference ' + ref)
    symbol = matches[0]
    at = one(symbol, 'at')
    if Decimal(at[3]) != 0 or children(symbol, 'mirror') or one(symbol, 'unit')[1] != '1':
        raise ValueError('Rotated/mirrored/multi-unit exception needs explicit review')
    pins = [pin for pin in children(symbol, 'pin') if pin[1] == number]
    if len(pins) != 1:
        raise ValueError('Missing/ambiguous pin UUID')
    pin_uuid = one(pins[0], 'uuid')[1]
    lib_id = one(symbol, 'lib_id')[1]
    libraries = [s for s in children(one(schematic, 'lib_symbols'), 'symbol') if s[1] == lib_id]
    if len(libraries) != 1:
        raise ValueError('Missing exact embedded symbol definition')
    lib_pins = [pin for unit in children(libraries[0], 'symbol') for pin in children(unit, 'pin')
                if one(pin, 'number')[1] == number]
    if len(lib_pins) != 1:
        raise ValueError('Missing/ambiguous embedded library pin')
    location = one(lib_pins[0], 'at')
    # KiCad schematic IU = 100 nm (10,000/mm); library Y is inverted.
    # Do not use JSON report coordinates: some CLI builds use PCB-unit scaling.
    x = (Decimal(at[1]) + Decimal(location[1])) * 10000
    y = (Decimal(at[2]) - Decimal(location[2])) * 10000
    if x != int(x) or y != int(y):
        raise ValueError('Pin not representable in schematic internal units')
    return {'uuid': pin_uuid, 'symbol_uuid': one(symbol, 'uuid')[1],
            'x': int(x), 'y': int(y), 'type': lib_pins[0][1],
            'name': one(lib_pins[0], 'name')[1], 'lib_id': lib_id}


def approved_marker(report, xml_root, schematic):
    """Validate only U10.5 open-drain ST and PWR1.1 on the real GND net."""
    components = {comp.attrib['ref']: comp for comp in xml_root.findall('components/comp')}
    if components['U10'].findtext('value') != 'LM66100DCKR':
        raise ValueError('U10 is not the reviewed LM66100DCKR')
    if components['PWR1'].findtext('value') != 'PWR_FLAG':
        raise ValueError('PWR1 is not the reviewed power flag')
    pins = {ref: pin_geometry(schematic, ref, num) for ref, num in [('U10', '5'), ('PWR1', '1')]}
    for ref, geometry in pins.items():
        if components[ref].findtext('tstamps') != geometry['symbol_uuid']:
            raise ValueError('Fresh XML/schematic symbol UUID mismatch')
    if pins['U10']['type'] != 'open_collector' or pins['PWR1']['type'] != 'power_out':
        raise ValueError('Electrical pin types must not be weakened to bypass ERC')
    if pins['U10']['name'] != '~{ST}' or pins['U10']['lib_id'] != 'ESP32_CC1101:LM66100':
        raise ValueError('Only the reviewed LM66100 ST definition is supported')
    nets = {(node.attrib['ref'], node.attrib['pin']): (net.attrib['name'], node.attrib)
            for net in xml_root.findall('nets/net') for node in net.findall('node')}
    for ref, num in [('U10', '5'), ('U10', '2'), ('PWR1', '1')]:
        if nets[(ref, num)][0] != '/GND':
            raise ValueError('Exception only valid for the named GND net')
    if nets[('U10', '5')][1].get('pintype') != 'open_collector':
        raise ValueError('XML ST pin must remain open_collector')
    if nets[('PWR1', '1')][1].get('pintype') != 'power_out':
        raise ValueError('XML ground flag type mismatch')
    sheet_path = '/' + one(schematic, 'uuid')[1]
    candidates = []
    expected = {pins['U10']['uuid'], pins['PWR1']['uuid']}
    for sheet in report['sheets']:
        for item in sheet['violations']:
            if (item['type'] == 'pin_to_pin' and len(item['items']) == 2 and
                    {part['uuid'] for part in item['items']} == expected):
                if sheet['uuid_path'] != sheet_path or sheet['path'] != '/':
                    raise ValueError('Only the reviewed root-sheet marker is supported')
                candidates.append(item)
    if len(candidates) != 1:
        raise ValueError('Expected exactly one fresh U10.5/PWR1.1 ERC marker')
    item = candidates[0]
    first, second = [part['uuid'] for part in item['items']]
    main = next(pin for pin in pins.values() if pin['uuid'] == first)
    # KiCad 10.0.6 SCH_MARKER::SerializeToString uses eight pipe-delimited
    # fields; pin-pair ERC assigns sheet-specific and both item sheet paths.
    return '|'.join(['pin_to_pin', str(main['x']), str(main['y']), first, second,
                     sheet_path, sheet_path, sheet_path])


def prepare_project(project, marker):
    updated = copy.deepcopy(project)
    settings = updated.setdefault('erc', {})
    for entry in settings.get('erc_exclusions', []):
        if not (isinstance(entry, list) and len(entry) == 2 and
                isinstance(entry[1], str) and entry[1].startswith('A4-LM66100-ST-GND:')):
            raise ValueError('Unrelated ERC exclusion exists; refusing to replace it')
    settings['erc_exclusions'] = [[marker, COMMENT]]
    return updated


def violations(report):
    return [item for sheet in report['sheets'] for item in sheet['violations']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kicad-cli', default='kicad-cli')
    parser.add_argument('--schematic', type=Path, default=ROOT / 'hardware/esp32-cc1101-multiband.kicad_sch')
    args = parser.parse_args()
    version = subprocess.check_output([args.kicad_cli, 'version'], text=True).strip()
    if version != '10.0.6':
        raise ValueError('ERC serialization only reviewed for KiCad 10.0.6, got ' + version)
    source = args.schematic.resolve()
    project = source.with_suffix('.kicad_pro')
    original = project.read_text()
    schematic_text = source.read_text()
    schematic = sexpr(schematic_text)
    # Remove only this script's previous marker before gathering fresh ERC.
    # Regeneration changes UUIDs: leaving a stale exclusion in place can cause
    # an extra orphaned marker. Unrelated exclusions are rejected, not erased.
    clean_project = prepare_project(json.loads(original), '')
    clean_project['erc']['erc_exclusions'] = []
    cleared = json.dumps(clean_project, indent=2) + '\n'
    written_texts = {original, cleared}
    project.write_text(cleared)
    try:
        with tempfile.TemporaryDirectory(prefix='cc1101-erc-exception-') as directory:
            directory = Path(directory)
            xml_path, erc_path = directory / 'fresh.xml', directory / 'erc.json'
            subprocess.run([args.kicad_cli, 'sch', 'export', 'netlist', '--format', 'kicadxml',
                            '--output', str(xml_path), str(source)], check=True, capture_output=True, text=True)

            def run_erc(all_severities):
                command = [args.kicad_cli, 'sch', 'erc', '--format', 'json', '--output', str(erc_path)]
                if all_severities:
                    command.append('--severity-all')
                subprocess.run(command + [str(source)], check=True, capture_output=True, text=True)
                return json.loads(erc_path.read_text())

            before = run_erc(True)
            marker = approved_marker(before, ET.parse(xml_path).getroot(), schematic)
            if len(violations(before)) != 1:
                raise ValueError('Other ERC items remain; this script will not exclude them')
            updated = prepare_project(json.loads(original), marker)
            if source.read_text() != schematic_text or project.read_text() != cleared:
                raise ValueError('Design changed during exclusion preparation; rerun')
            # Mechanical update of one native project exclusion; no rule changes.
            final_text = json.dumps(updated, indent=2) + '\n'
            written_texts.add(final_text)
            project.write_text(final_text)
            try:
                all_items = run_erc(True)
                if approved_marker(all_items, ET.parse(xml_path).getroot(), schematic) != marker:
                    raise ValueError('Native marker identity changed')
                items = violations(all_items)
                if len(items) != 1 or items[0].get('excluded') is not True:
                    raise ValueError('Native ERC did not recognize exactly one intended exclusion: ' + json.dumps(items))
                if violations(run_erc(False)):
                    raise ValueError('Unexcluded native ERC violations remain')
            except Exception:
                raise
    except Exception:
        if project.read_text() in written_texts:
            project.write_text(original)
        else:
            raise RuntimeError('Project changed concurrently; refusing to overwrite it during rollback')
        raise
    print('PASS: native ERC = 0 unexcluded; 1 documented LM66100 ST/GND exclusion.')
    print('No pin-type or global rule-severity changes. Regenerate after schematic UUID changes.')
    print(marker)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
