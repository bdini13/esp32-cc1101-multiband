#!/usr/bin/env python3
"""Fail-closed export tests. Approvals are synthetic fixtures, never repo records."""
import argparse
import contextlib
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import export_manufacturing as e


class ExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='manufacturing-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.addCleanup(patch.stopall)
        patch.object(e, 'ROOT', self.root).start()
        for name in ('hardware', 'docs', 'tools'):
            (self.root / name).mkdir()
        self.board = self.root / 'hardware/A6-routing-candidate.kicad_pcb'
        self.parts = {
            'R1': ('R_0402', '10k', 'F.Cu', 'smd'),
            'R2': ('R_0402', '10k', 'B.Cu', 'smd'),
            'C3': ('C_0603', '4.7uF', 'B.Cu', 'smd'),
            'J2': ('SMA', 'SMA', 'F.Cu', 'through_hole'),
            'R78': ('R_0402', '0R', 'F.Cu', 'smd'),
            'R79': ('R_0805', '0.47R', 'F.Cu', 'smd'),
            'C77': ('C_1206', '22uF', 'F.Cu', 'smd'),
            'C78': ('C_1206', '22uF', 'F.Cu', 'smd'),
            'C8': ('C_0603', 'DNP', 'F.Cu', 'smd dnp'),
            'TP1': ('TestPoint', 'GND', 'F.Cu', 'exclude_from_bom exclude_from_pos_files'),
            'MH1': ('MountingHole_2.7mm_M2.5', 'Hole', 'F.Cu', 'exclude_from_bom exclude_from_pos_files'),
        }
        self.write_board()
        (self.root / 'hardware/A6-routing-candidate.kicad_pro').write_text('{}')
        (self.root / 'hardware/design.kicad_sch').write_text('TEST FIXTURE')
        self.metadata = self.root / 'hardware/design-revision.json'
        self.metadata.write_text(json.dumps({
            'schema_version': 1, 'revision': 'A6', 'board': self.board.name,
            'schematic': 'design.kicad_sch', 'engineering_items_file': 'engineering-items.json'}))
        self.ledger = self.root / 'hardware/engineering-items.json'
        self.ledger.write_text(json.dumps({'schema_version': 1, 'revision': 'A6', 'items': [
            {'id': 'rf', 'status': 'closed', 'summary': 'TEST FIXTURE ONLY',
             'evidence': [e.COMMISSIONING]}]}))
        self.reviews = self.root / 'hardware/preorder-reviews.json'
        self.reviews.write_text(json.dumps({'revision': 'A6', 'reviews': [
            {'id': name, 'status': 'approved', 'requirement': 'TEST ONLY',
             'reviewer': 'TEST FIXTURE ONLY', 'evidence': 'TEST FIXTURE ONLY'}
            for name in sorted(e.p.REQUIRED_REVIEWS)]}))
        (self.root / e.COMMISSIONING).write_text('TEST FIXTURE.\n')
        self.bom = []
        for ref, (footprint, value, _, _) in self.parts.items():
            if ref == 'MH1':
                continue
            qty = int(ref in {'R1', 'R2', 'C3', 'J2', 'R78', 'R79', 'C77', 'C78'})
            self.bom.append({'Reference': ref, 'Value': value, 'Footprint': 'TestLib:' + footprint,
                             'Proposed part': {'R1': 'MPN,fixture', 'R2': 'MPN,fixture',
                                               'C78': 'TEST-C77'}.get(ref, 'TEST-' + ref),
                             'DNP': 'yes' if ref == 'C8' else 'no', 'Qty per board': str(qty),
                             'Qty for five': str(qty * 5),
                             'Status': 'PART' if qty or ref == 'C8' else 'PCB_FEATURE_NO_PURCHASE',
                             'Notes': ''})
        self.write_bom()
        self.sourcing = [
            {'Designator': refs, 'Footprint': footprint, 'LCSC Part #': code, 'Order MPN': mpn,
             'BOM MPN': mpn, 'Qty per board': str(refs.count(',') + 1), 'JLC rotation offset': offset}
            for refs, footprint, code, mpn, offset in (
                ('R1,R2', 'R_0402', 'C1', 'MPN,fixture', '0'), ('R78', 'R_0402', 'C2', 'TEST-R78', '0'),
                ('R79', 'R_0805', 'C5', 'TEST-R79', '0'),
                ('C77,C78', 'C_1206', 'C6', 'TEST-C77', '0'), ('C3', 'C_0603', 'C3', 'TEST-C3', '270'),
                ('J2', 'SMA', 'C4', 'TEST-J2', '0'))]
        self.write_sourcing()
        self.bind_test_approvals()
        self.args = argparse.Namespace(metadata=self.metadata, kicad_cli='fake-kicad',
                                       kicad_python='fake-pcbnew', review=False,
                                       output=self.root / 'fabrication/test-package')
        self.calls = []
        self.report_changes = {}
        self.preflight_return = 0
        self.mutate_preflight = False
        self.mutate_export = False
        self.omit = None
        self.native_changes = {}
        patch.object(e.subprocess, 'run', side_effect=self.fake_run).start()

    def bind_test_approvals(self):
        _, current = e.state(self.metadata)
        reviews = json.loads(self.reviews.read_text())
        for review in reviews['reviews']:
            review['design_fingerprint'] = current['design_fingerprint']
        self.reviews.write_text(json.dumps(reviews))

    def write_board(self):
        footprints = []
        for ref, (footprint, value, side, attr) in self.parts.items():
            footprints.append(f'(footprint "{footprint}" (layer "{side}") (at 10 20 90) '
                              f'(property "Reference" "{ref}") (property "Value" "{value}") '
                              f'(attr {attr}))')
        self.board.write_text('(kicad_pcb (layers (0 "F.Cu" signal) (4 "In1.Cu" signal) '
                              '(6 "In2.Cu" signal) (2 "B.Cu" signal)) ' + ' '.join(footprints) +
                              '(gr_line (start 0 0) (end 28 0) (layer "Edge.Cuts"))'
                              '(gr_line (start 28 0) (end 28 90) (layer "Edge.Cuts"))'
                              '(gr_line (start 28 90) (end 0 90) (layer "Edge.Cuts"))'
                              '(gr_line (start 0 90) (end 0 0) (layer "Edge.Cuts")))')

    def write_bom(self):
        e.write_csv(self.root / 'hardware/bom.csv', tuple(self.bom[0]), self.bom)

    def write_sourcing(self):
        e.write_csv(self.root / e.SOURCING, tuple(self.sourcing[0]), self.sourcing)

    def fake_run(self, command, **kwargs):
        self.calls.append(command)
        output = Path(command[command.index('--output') + 1]) if '--output' in command else None
        if len(command) > 1 and command[1].endswith('/preflight.py'):
            _, expected = e.state(self.metadata)
            report = {'report_type': 'prototype_preflight', 'schema_version': 2,
                      'status': 'REQUIRES_OWNER_ORDER_APPROVAL', 'blockers': [],
                      'erc': {'sheets': [{'violations': []}]},
                      'candidate_drc': {'violations': [], 'unconnected_items': []},
                      'artifact_audit': {'checks': [{'pass': True}]},
                      'route_screens': {'checks': [{'pass': True}]},
                      'kicad_version': e.KICAD_VERSION, **expected, **self.report_changes}
            if self.omit != 'preflight':
                output.write_text(json.dumps(report))
            if self.mutate_preflight:
                self.board.write_text(self.board.read_text() + '\n')
            return subprocess.CompletedProcess(command, self.preflight_return, '', '')
        if command[1:] == ['version']:
            return subprocess.CompletedProcess(command, 0, e.KICAD_VERSION + '\n', '')
        kind = command[3]
        if kind == 'pos':
            rows = []
            for ref, (footprint, value, side, attr) in self.parts.items():
                if 'exclude_from_pos_files' in attr or 'dnp' in attr or ref == self.omit:
                    continue
                row = {'Ref': ref, 'Val': value, 'Package': footprint,
                       'PosX': '10.000000', 'PosY': '-20.000000', 'Rot': '90.000000',
                       'Side': 'top' if side == 'F.Cu' else 'bottom'}
                row.update(self.native_changes.get(ref, {}))
                rows.append(row)
            e.write_csv(output, ('Ref', 'Val', 'Package', 'PosX', 'PosY', 'Rot', 'Side'), rows)
        elif kind == 'svg':
            output.write_text('<svg xmlns="http://www.w3.org/2000/svg" '
                              'width="28mm" height="90mm" viewBox="0 0 28 90">'
                              '<path d="M 0,0 L 28,90" />' +
                              ('<text>C3</text><g><desc>R2</desc></g>' if '--mirror' in command else '') + '</svg>')
            if self.mutate_export:
                (self.root / 'docs/constraint.md').write_text('Changed RF constraint')
        elif kind == 'gerbers':
            for layer in e.GERBER_LAYERS:
                if layer != self.omit:
                    (output / ('fixture-' + layer.replace('.', '_') + '.gbr')).write_text('TEST ONLY')
        elif kind == 'drill':
            for name in ('fixture-PTH.drl', 'fixture-NPTH.drl', 'map.svg', 'drill-report.txt'):
                if name != self.omit:
                    (output / name).write_text('TEST ONLY')
        else:
            self.fail('Unexpected command ' + repr(command))
        return subprocess.CompletedProcess(command, 0, '', '')

    def export_kinds(self):
        return [call[3] for call in self.calls if len(call) > 3 and call[1:3] == ['pcb', 'export']]

    def test_review_only_no_release_or_fabrication(self):
        self.args.review = True
        ledger = json.loads(self.ledger.read_text())
        ledger['items'][0]['status'] = 'open'
        self.ledger.write_text(json.dumps(ledger))
        output = e.export(self.args)
        self.assertEqual(set(path.name for path in output.iterdir()), {
            'assembly-front.svg', 'assembly-back.svg', 'NOT_FOR_ORDER-positions.csv',
            'README.txt', 'manifest.json'})
        self.assertEqual(self.export_kinds(), ['pos', 'svg', 'svg'])
        self.assertFalse(any('/preflight.py' in ' '.join(call) for call in self.calls))
        self.assertTrue((output / 'NOT_FOR_ORDER-positions.csv').read_text().startswith('# NOT_FOR_ORDER'))
        for path in output.glob('*.svg'):
            svg = ET.parse(path).getroot()
            self.assertTrue(any('NOT_FOR_ORDER' in (node.text or '') for node in svg.iter()))
            self.assertLess(float(svg.attrib['viewBox'].split()[1]), 0)
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(manifest['status'], 'NOT_FOR_ORDER')
        self.assertEqual(manifest['bottom_populated_references'], ['C3', 'R2'])

    def test_svg_offboard_geometry_retained_and_banner_outside_safety_margin(self):
        path = self.root / 'offboard.svg'
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="28mm" height="90mm" '
                        'viewBox="0 0 28 90"><g id="native" transform="translate(0 0) scale(1 1)">'
                        '<path id="antenna-connector" d="M 20,-8 L 26,-8 L 26,0" />'
                        '<path id="offboard-labels" d="M -8,4 L 36,4 L 36,98" /></g></svg>')
        native = ET.parse(path).getroot()[0]
        e.label_svg(path, 'NOT_FOR_ORDER - A4')
        svg = ET.parse(path).getroot()
        self.assertEqual(ET.tostring(svg[0]), ET.tostring(native))
        x, y, width, height = map(float, svg.attrib['viewBox'].split())
        self.assertEqual(x, -9)
        self.assertEqual(x + width, 37)
        self.assertAlmostEqual(y + height, 99)
        self.assertLess(y, -9)
        rectangle = svg[-1][0]
        banner_bottom = float(rectangle.attrib['y']) + float(rectangle.attrib['height'])
        self.assertLess(banner_bottom + float(rectangle.attrib['stroke-width']) / 2, -9)
        self.assertEqual(svg[0].attrib['transform'], 'translate(0 0) scale(1 1)')

    def test_svg_expansion_preserves_physical_scale_and_aspect(self):
        path = self.root / 'scaled.svg'
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="72mm" '
                        'viewBox="10 20 90 36"><path d="M 10,20 L 100,56" /></svg>')
        e.label_svg(path, 'NOT_FOR_ORDER - A4')
        svg = ET.parse(path).getroot()
        x, y, width, height = map(float, svg.attrib['viewBox'].split())
        physical_width = float(svg.attrib['width'].removesuffix('mm'))
        physical_height = float(svg.attrib['height'].removesuffix('mm'))
        self.assertAlmostEqual(physical_width / width, 2)
        self.assertAlmostEqual(physical_height / height, 2)
        self.assertAlmostEqual(physical_width / physical_height, width / height)
        self.assertEqual(x, 1)
        self.assertAlmostEqual(y + height, 65)
        self.assertEqual(svg[0].attrib['d'], 'M 10,20 L 100,56')

    def test_svg_unknown_physical_dimensions_fail_without_publishing(self):
        path = self.root / 'unknown-scale.svg'
        original = '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="90mm" viewBox="0 0 28 90" />'
        path.write_text(original)
        with self.assertRaisesRegex(ValueError, 'physical width'):
            e.label_svg(path, 'NOT_FOR_ORDER')
        self.assertEqual(path.read_text(), original)

    def test_missing_top_references_added_at_actual_board_positions_only(self):
        path = self.root / 'references.svg'
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="28mm" height="90mm" '
                        'viewBox="0 0 28 90"><path id="native" d="M 0,0 L 28,90" />'
                        '<text>R1</text></svg>')
        source = self.board.read_bytes()
        parts = e.board_parts(self.board)
        result = e.assembly_references(path, self.board, 'front', parts, e.population(parts))
        self.assertEqual(result['added_reference_labels'], ['C77', 'C78', 'J2', 'R78', 'R79'])
        self.assertEqual(result['unrepresented_references'], [])
        svg = ET.parse(path).getroot()
        label = next(node for node in svg.iter() if node.get('data-reference') == 'J2')
        self.assertEqual((label.get('x'), label.get('y')), ('10', '20'))
        self.assertEqual(svg[0].attrib, {'id': 'native', 'd': 'M 0,0 L 28,90'})
        self.assertEqual(self.board.read_bytes(), source)
        self.assertFalse(any(node.get('data-reference') in {'C8', 'TP1', 'R2'} for node in svg.iter()))

    def test_reference_overlay_rejects_unreviewed_origin_scale_or_bottom_mapping(self):
        path = self.root / 'references.svg'
        parts = e.board_parts(self.board)
        populated = e.population(parts)
        for viewbox, width, side in (('1 0 28 90', '28mm', 'front'), ('0 0 28 90', '56mm', 'front'),
                                     ('0 0 36 90', '36mm', 'front'), ('0 0 28 90', '28mm', 'back')):
            with self.subTest(viewbox=viewbox, width=width, side=side):
                path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
                                f'height="90mm" viewBox="{viewbox}" />')
                with self.assertRaises(ValueError):
                    e.assembly_references(path, self.board, side, parts, populated)
        self.board.write_text(self.board.read_text().replace('(start 0 0)', '(start 1 0)'))
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="28mm" height="90mm" '
                        'viewBox="0 0 28 90" />')
        with self.assertRaisesRegex(ValueError, 'origin'):
            e.assembly_references(path, self.board, 'front', parts, populated)

    def test_manufacturing_fresh_gate_and_exact_five(self):
        output = e.export(self.args)
        self.assertTrue(self.calls[1][1].endswith('/preflight.py'))
        self.assertIn('--kicad-python', self.calls[1])
        bom = e.csv_rows(output / 'bom-five-boards.csv')
        resistor = next(row for row in bom if row['MPN'] == 'MPN,fixture')
        self.assertEqual((resistor['References'], resistor['Qty per board'], resistor['Qty for five']),
                         ('R1 R2', '2', '10'))
        self.assertEqual(sum(int(row['Qty for five']) for row in bom), 40)
        self.assertFalse(list(output.glob('*loose*')))
        positions = e.csv_rows(output / 'cpl-native-kicad.csv')
        self.assertEqual({row['Reference'] for row in positions},
                         {'R1', 'R2', 'C3', 'J2', 'R78', 'R79', 'C77', 'C78'})
        self.assertEqual(next(row for row in positions if row['Reference'] == 'C3')['Side'], 'bottom')
        self.assertEqual(next(row for row in positions if row['Reference'] == 'J2')['Mount'], 'THT')
        self.assertTrue((output / 'commissioning.md').is_file())
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(manifest['quantity'], 5)
        self.assertEqual(sum(len(side['fitted_references'])
                             for side in manifest['assembly_reference_coverage'].values()), 8)
        self.assertTrue(all(side['unrepresented_references'] == []
                            for side in manifest['assembly_reference_coverage'].values()))
        self.assertEqual(manifest['status'], 'REQUIRES_OWNER_ORDER_APPROVAL')
        for filename, digest in manifest['files_sha256'].items():
            self.assertEqual(e.hashlib.sha256((output / filename).read_bytes()).hexdigest(), digest)

    def test_blockers_reject_before_any_placement_or_fab_export(self):
        self.report_changes = {'blockers': ['RF validation pending'], 'status': 'BLOCKED'}
        with self.assertRaisesRegex(ValueError, 'BLOCKED'):
            e.export(self.args)
        self.assertEqual(self.export_kinds(), [])
        self.assertFalse(self.args.output.exists())

    def test_nonempty_blockers_cannot_hide_behind_good_status(self):
        self.report_changes = {'blockers': ['Unresolved engineering']}
        with self.assertRaisesRegex(ValueError, 'BLOCKED'):
            e.export(self.args)

    def test_open_ledger_cannot_hide_behind_good_status(self):
        ledger = json.loads(self.ledger.read_text())
        ledger['items'][0]['status'] = 'requires_measurement'
        self.ledger.write_text(json.dumps(ledger))
        self.bind_test_approvals()
        with self.assertRaisesRegex(ValueError, 'Engineering item unresolved'):
            e.export(self.args)
        self.assertEqual(self.export_kinds(), [])

    def test_pending_reviews_cannot_hide_behind_good_status(self):
        reviews = json.loads(self.reviews.read_text())
        reviews['reviews'][0]['status'] = 'pending'
        self.reviews.write_text(json.dumps(reviews))
        with self.assertRaisesRegex(ValueError, 'Owner sign-off pending'):
            e.export(self.args)

    def test_postprototype_items_export_explicitly_open_not_validated(self):
        ledger = json.loads(self.ledger.read_text())
        ledger['items'][0].update(stage='hardware_validation', status='requires_measurement')
        self.ledger.write_text(json.dumps(ledger))
        self.bind_test_approvals()
        output = e.export(self.args)
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertTrue(manifest['prototype_only'])
        self.assertFalse(manifest['hardware_validated'])
        self.assertFalse(manifest['product_release_approved'])
        self.assertEqual(manifest['deferred_engineering_items'][0]['status'], 'requires_measurement')
        self.assertIn('rf (hardware_validation, requires_measurement)', (output / 'README.txt').read_text())

    def test_drc_violation_cannot_hide_behind_good_status(self):
        self.report_changes = {'candidate_drc': {'violations': ['TEST DRC FAILURE'], 'unconnected_items': []}}
        with self.assertRaisesRegex(ValueError, 'candidate_drc_violations'):
            e.export(self.args)

    def test_failed_preflight_exit_rejects_even_good_report(self):
        self.preflight_return = 2
        with self.assertRaisesRegex(ValueError, 'BLOCKED'):
            e.export(self.args)

    def test_missing_report_rejects(self):
        self.omit = 'preflight'
        with self.assertRaisesRegex(RuntimeError, 'did not produce'):
            e.export(self.args)

    def test_report_binding_all_fields(self):
        for key in ('revision', 'board', 'schematic', 'fingerprint_schema', 'design_fingerprint',
                    'input_sha256', 'review_requirements_sha256', 'review_records_sha256'):
            with self.subTest(key=key):
                self.report_changes = {key: 'STALE'}
                with self.assertRaisesRegex(ValueError, 'mismatch'):
                    e.export(self.args)
                self.assertFalse(self.args.output.exists())

    def test_wrong_report_schema_or_version_rejects(self):
        for changes in ({'schema_version': 1}, {'report_type': 'other'}, {'kicad_version': '11'}):
            with self.subTest(changes=changes):
                self.report_changes = changes
                with self.assertRaises(ValueError):
                    e.export(self.args)

    def test_mutation_during_preflight_rejects(self):
        self.mutate_preflight = True
        with self.assertRaisesRegex(ValueError, 'changed during preflight'):
            e.export(self.args)
        self.assertFalse(self.args.output.exists())

    def test_mutation_during_export_rejects_without_publishing(self):
        self.mutate_export = True
        with self.assertRaisesRegex(ValueError, 'changed during export'):
            e.export(self.args)
        self.assertFalse(self.args.output.exists())
        self.assertEqual(list(self.args.output.parent.iterdir()), [])

    def test_existing_output_never_overwritten(self):
        self.args.output.mkdir(parents=True)
        marker = self.args.output / 'user-data'
        marker.write_text('Preserve this')
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            e.export(self.args)
        self.assertEqual(marker.read_text(), 'Preserve this')
        self.assertEqual(self.calls, [])

    def test_destination_must_be_new_fabrication_child(self):
        for output in (self.root, self.root / 'fabrication', self.root / 'reports/package'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                e.output_path(output)

    def test_external_output_symlink_rejects(self):
        with tempfile.TemporaryDirectory() as external:
            (self.root / 'fabrication').symlink_to(external)
            with self.assertRaises(ValueError):
                e.output_path(self.args.output)

    def test_review_can_publish_only_marked_drawings_under_output(self):
        self.args.review = True
        self.args.output = self.root / 'output/A4-review'
        output = e.export(self.args)
        self.assertTrue((output / 'NOT_FOR_ORDER-positions.csv').is_file())
        self.assertFalse((output / 'gerbers').exists())
        self.assertFalse((output / 'bom-five-boards.csv').exists())

    def test_production_cannot_use_public_output_directory(self):
        with self.assertRaises(ValueError):
            e.output_path(self.root / 'output/A4-production', review=False)

    def test_review_output_root_and_escape_rejected(self):
        for path in (self.root / 'output', self.root / 'output/../docs/review', self.root.parent / 'escape'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                e.output_path(path, review=True)
        with tempfile.TemporaryDirectory() as external:
            (self.root / 'output').symlink_to(external)
            with self.assertRaises(ValueError):
                e.output_path(self.root / 'output/review', review=True)

    def test_cli_has_no_force_or_stale_report_bypass(self):
        for flag in ('--force', '--preflight-report', '--quantity', '--rev'):
            with self.subTest(flag=flag), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    e.main(['--output', str(self.args.output), '--review', flag])

    def test_cli_requires_pcbnew_outside_review(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            e.main(['--output', str(self.args.output)])

    def test_missing_current_board_never_falls_back(self):
        self.board.rename(self.board.with_name('A3-routing-candidate.kicad_pcb'))
        with self.assertRaisesRegex(ValueError, 'missing'):
            e.export(self.args)

    def test_missing_gerber_or_drill_prevents_publication(self):
        for missing in ('In1.Cu', 'B.Mask', 'fixture-NPTH.drl', 'map.svg', 'drill-report.txt'):
            with self.subTest(missing=missing):
                self.omit = missing
                with self.assertRaisesRegex(ValueError, 'Missing'):
                    e.export(self.args)
                self.assertFalse(self.args.output.exists())

    def test_population_rejects_missing_mpn_duplicate_and_quantity_drift(self):
        original = [dict(row) for row in self.bom]
        for field, value in (('Proposed part', ''), ('Qty for five', '6'), ('Qty per board', '2'),
                             ('DNP', 'yes'), ('Footprint', 'Other:R_0603'), ('Value', '1k')):
            with self.subTest(field=field):
                self.bom = [dict(row) for row in original]
                self.bom[0][field] = value
                self.write_bom()
                with self.assertRaises(ValueError):
                    e.population(e.board_parts(self.board))
        self.bom = original + [original[0]]
        self.write_bom()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            e.population(e.board_parts(self.board))

    def test_full_footprint_library_mismatch_rejects(self):
        self.parts['R1'] = ('WrongLib:R_0402', '10k', 'F.Cu', 'smd')
        self.write_board()
        with self.assertRaisesRegex(ValueError, 'footprint'):
            e.population(e.board_parts(self.board))

    def test_dnp_board_flag_must_match_bom(self):
        self.parts['C8'] = ('C_0603', 'DNP', 'F.Cu', 'smd')
        self.write_board()
        with self.assertRaisesRegex(ValueError, 'DNP mismatch'):
            e.population(e.board_parts(self.board))

    def test_every_exportable_revision_has_real_instructions(self):
        root = Path(e.__file__).resolve().parents[1]
        for revision, document in e.COMMISSIONING_BY_REVISION.items():
            with self.subTest(revision=revision):
                self.assertTrue((root / document).is_file())
        guide = (root / e.COMMISSIONING_BY_REVISION['A6']).read_text()
        self.assertIn('no jumper', guide)
        self.assertEqual(set(e.COMMISSIONING_BY_REVISION), {'A6'})

    def test_boards_must_ship_ready_to_run(self):
        original = [dict(row) for row in self.bom]
        self.parts['TP1'] = ('SolderJumper_Open', 'GND', 'F.Cu', 'exclude_from_bom exclude_from_pos_files')
        self.write_board()
        next(row for row in self.bom if row['Reference'] == 'TP1')['Footprint'] = 'TestLib:SolderJumper_Open'
        self.write_bom()
        with self.assertRaisesRegex(ValueError, 'without a jumper'):
            e.population(e.board_parts(self.board))
        self.parts['TP1'] = ('TestPoint', 'GND', 'F.Cu', 'exclude_from_bom exclude_from_pos_files')
        self.write_board()
        self.bom = [row for row in original if row['Reference'] != 'R78']
        self.write_bom()
        with self.assertRaisesRegex(ValueError, 'missing from BOM: R78'):
            e.population(e.board_parts(self.board))
        del self.parts['R78']
        self.write_board()
        with self.assertRaisesRegex(ValueError, 'R78 power link'):
            e.population(e.board_parts(self.board))

    def test_plug_in_damper_must_be_fitted(self):
        bom, parts = self.bom, self.parts
        for ref in ('R79', 'C77', 'C78'):
            with self.subTest(ref=ref):
                self.bom = [row for row in bom if row['Reference'] != ref]
                self.parts = {name: part for name, part in parts.items() if name != ref}
                self.write_board()
                self.write_bom()
                with self.assertRaisesRegex(ValueError, 'R79, C77 and C78'):
                    e.population(e.board_parts(self.board))

    def test_jlcpcb_upload_set(self):
        output = e.export(self.args)
        bom = {row['JLCPCB Part #']: row for row in e.csv_rows(output / 'jlcpcb-bom.csv')}
        self.assertEqual(bom['C1']['Designator'], 'R1,R2')
        self.assertEqual(set(bom), {'C1', 'C2', 'C3', 'C4', 'C5', 'C6'})
        cpl = {row['Designator']: row for row in e.csv_rows(output / 'jlcpcb-cpl.csv')}
        self.assertEqual(set(cpl), {'R1', 'R2', 'C3', 'J2', 'R78', 'R79', 'C77', 'C78'})
        self.assertEqual((cpl['R1']['Layer'], cpl['R1']['Rotation']), ('Top', '90'))
        # Bottom: (180 - 90) + 270 = 360 -> 0
        self.assertEqual((cpl['C3']['Layer'], cpl['C3']['Rotation']), ('Bottom', '0'))
        self.assertEqual((cpl['R1']['Mid X'], cpl['R1']['Mid Y']), ('10.0mm', '-20.0mm'))
        with zipfile.ZipFile(output / 'jlcpcb-gerbers.zip') as archive:
            names = archive.namelist()
        self.assertEqual(len(names), len(e.GERBER_LAYERS) + 2)
        self.assertTrue(all(name.endswith(('.gbr', '.drl')) for name in names))

    def test_jlcpcb_angles_stay_between_0_and_360(self):
        for native, side, offset, expected in (('-90', 'top', '0', 270), ('-37.5', 'top', '0', 322.5),
                                               ('-90', 'bottom', '90', 0), ('180', 'bottom', '270', 270),
                                               ('90', 'top', '270', 0)):
            with self.subTest(native=native, side=side, offset=offset):
                self.assertEqual(e.jlc_rotation(native, side, offset), expected)

    def test_sourcing_must_match_fitted_parts_exactly(self):
        original = [dict(row) for row in self.sourcing]
        for index, field, value in ((0, 'Designator', 'R1'), (1, 'LCSC Part #', ''), (2, 'BOM MPN', 'other'),
                                    (3, 'Footprint', 'Other'), (1, 'Designator', 'C8'), (1, 'Designator', 'R1')):
            with self.subTest(index=index, field=field, value=value):
                self.sourcing = [dict(row) for row in original]
                self.sourcing[index][field] = value
                self.sourcing[index]['Qty per board'] = str(self.sourcing[index]['Designator'].count(',') + 1)
                self.write_sourcing()
                with self.assertRaises(ValueError):
                    e.sourcing(e.population(e.board_parts(self.board)))

    def test_pad_centre_follows_offset_rotated_pads_not_anchor(self):
        def centre(angle, pads):
            return e.pad_centre(e.sexpr(f'(footprint "X" (at 10 20 {angle}) {pads})'))
        pads = ('(pad "1" smd rect (at 1 0 {a}) (size 1 2) (layers "F.Cu"))'
                '(pad "2" smd rect (at 3 0 {a}) (size 1 2) (layers "F.Cu"))'
                '(pad "" np_thru_hole circle (at 9 9) (size 1 1) (layers "*.Cu"))')
        self.assertEqual(centre(0, pads.format(a=0)), (12, 20))
        self.assertEqual(centre(90, pads.format(a=90)), (10, 18))
        self.assertEqual(e.pad_centre(e.sexpr('(footprint "X" (at 10 20))')), (10, 20))

    def test_missing_or_wrong_native_placement_rejects(self):
        for changes in ({'Side': 'top'}, {'PosX': 'NaN'}, {'PosY': '20'}, {'Package': 'Wrong'}, {'Rot': '0'}):
            with self.subTest(changes=changes):
                self.native_changes = {'C3': changes}
                with self.assertRaises(ValueError):
                    e.export(self.args)
        self.native_changes = {}
        self.omit = 'C3'
        with self.assertRaisesRegex(ValueError, 'Missing populated'):
            e.export(self.args)

    def test_source_constraints_and_review_signatures_bound(self):
        _, before = e.state(self.metadata)
        (self.root / 'docs/rf-limits.md').write_text('TEST RF LIMITS')
        _, after = e.state(self.metadata)
        self.assertNotEqual(before['design_fingerprint'], after['design_fingerprint'])
        reviews = json.loads(self.reviews.read_text())
        reviews['reviews'][0]['status'] = 'pending'
        self.reviews.write_text(json.dumps(reviews))
        _, last = e.state(self.metadata)
        self.assertNotEqual(after['review_records_sha256'], last['review_records_sha256'])
        self.assertEqual(after['design_fingerprint'], last['design_fingerprint'])

    def test_commands_preserve_sources_and_native_origin(self):
        e.export(self.args)
        for command in self.calls:
            self.assertFalse({'--check-zones', '--use-drill-file-origin', '--bottom-negate-x',
                              '--excellon-mirror-y', '--smd-only'} & set(command))
        drawings = [call for call in self.calls if len(call) > 3 and call[3] == 'svg']
        self.assertNotIn('--mirror', drawings[0])
        self.assertIn('--mirror', drawings[1])
        for command in drawings:
            layers = command[command.index('--layers') + 1]
            self.assertFalse(any(layer.endswith('.Cu') for layer in layers.split(',')))
            self.assertNotIn('--sketch-pads-on-fab-layers', command)

    def test_unreviewed_copper_stack_rejects(self):
        self.board.write_text(self.board.read_text().replace('In2.Cu', 'In3.Cu'))
        with self.assertRaisesRegex(ValueError, 'four-layer'):
            e.board_parts(self.board)


if __name__ == '__main__':
    unittest.main()
