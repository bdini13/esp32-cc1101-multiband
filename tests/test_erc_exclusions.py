#!/usr/bin/env python3
"""Fault-inject the narrow LM66100 exclusion; no real design writes."""
import copy
import contextlib
import io
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_erc_exclusions import approved_marker, pin_geometry, prepare_project, sexpr, COMMENT
import apply_erc_exclusions as exclusions

SCHEMATIC = '''(kicad_sch (uuid "sheet-id")
 (lib_symbols
  (symbol "ESP32_CC1101:LM66100" (symbol "LM66100_1_1"
   (pin open_collector line (at 12.7 0 180) (name "~{ST}") (number "5"))))
  (symbol "power:PWR_FLAG" (symbol "PWR_FLAG_1_1"
   (pin power_out line (at 0 0 90) (name "pwr") (number "1")))))
 (symbol (lib_id "ESP32_CC1101:LM66100") (at 510.54 44.45 0) (unit 1)
  (uuid "u10-symbol") (property "Reference" "U10") (pin "5" (uuid "u10-st-pin")))
 (symbol (lib_id "power:PWR_FLAG") (at 134.62 82.55 0) (unit 1)
  (uuid "pwr-symbol") (property "Reference" "PWR1") (pin "1" (uuid "pwr-pin"))))'''
XML = '''<export><components>
 <comp ref="U10"><value>LM66100DCKR</value><tstamps>u10-symbol</tstamps></comp>
 <comp ref="PWR1"><value>PWR_FLAG</value><tstamps>pwr-symbol</tstamps></comp>
 </components><nets><net name="/GND">
 <node ref="U10" pin="5" pintype="open_collector"/>
 <node ref="U10" pin="2" pintype="power_in"/>
 <node ref="PWR1" pin="1" pintype="power_out"/>
 </net></nets></export>'''


class ExclusionTests(unittest.TestCase):
    def setUp(self):
        self.schematic = sexpr(SCHEMATIC)
        self.xml = ET.fromstring(XML)
        self.item = {'type': 'pin_to_pin', 'severity': 'error', 'items': [
            {'uuid': 'u10-st-pin', 'pos': {'x': 5.2324, 'y': .4445}},
            {'uuid': 'pwr-pin', 'pos': {'x': 1.3462, 'y': .8255}}]}
        self.report = {'sheets': [{'path': '/', 'uuid_path': '/sheet-id',
                                   'violations': [self.item]}]}

    def marker(self):
        return approved_marker(self.report, self.xml, self.schematic)

    def test_exact_eight_field_marker_uses_schematic_not_json_coordinate_scale(self):
        self.assertEqual(self.marker(), 'pin_to_pin|5232400|444500|u10-st-pin|pwr-pin|'
                                      '/sheet-id|/sheet-id|/sheet-id')

    def test_reverse_native_pin_order_uses_main_pin_location(self):
        self.item['items'].reverse()
        self.assertEqual(self.marker().split('|')[1:5],
                         ['1346200', '825500', 'pwr-pin', 'u10-st-pin'])

    def test_stale_pin_or_symbol_uuid_rejected(self):
        self.item['items'][0]['uuid'] = 'stale-pin'
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            self.marker()
        self.item['items'][0]['uuid'] = 'u10-st-pin'
        self.xml.find("components/comp[@ref='U10']/tstamps").text = 'stale-symbol'
        with self.assertRaisesRegex(ValueError, 'UUID mismatch'):
            self.marker()

    def test_not_ground_rejected(self):
        self.xml.find('nets/net').set('name', '/+3V3')
        with self.assertRaisesRegex(ValueError, 'GND'):
            self.marker()

    def test_weakened_pin_type_rejected(self):
        self.schematic = sexpr(SCHEMATIC.replace('open_collector', 'passive'))
        with self.assertRaisesRegex(ValueError, 'weakened'):
            self.marker()

    def test_wrong_component_or_pin_function_rejected(self):
        self.xml.find("components/comp[@ref='U10']/value").text = 'other-device'
        with self.assertRaisesRegex(ValueError, 'LM66100'):
            self.marker()
        self.xml = ET.fromstring(XML)
        self.schematic = sexpr(SCHEMATIC.replace('~{ST}', 'OTHER'))
        with self.assertRaisesRegex(ValueError, 'ST definition'):
            self.marker()

    def test_duplicate_marker_or_other_sheet_rejected(self):
        self.report['sheets'][0]['violations'].append(copy.deepcopy(self.item))
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            self.marker()
        self.report['sheets'][0]['violations'].pop()
        self.report['sheets'][0]['uuid_path'] = '/other-sheet'
        with self.assertRaisesRegex(ValueError, 'root-sheet'):
            self.marker()

    def test_unreviewed_transform_requires_new_review(self):
        self.schematic = sexpr(SCHEMATIC.replace('(at 510.54 44.45 0)', '(at 510.54 44.45 90)'))
        with self.assertRaisesRegex(ValueError, 'explicit review'):
            pin_geometry(self.schematic, 'U10', '5')

    def test_project_update_preserves_rules_and_is_idempotent(self):
        original = {'erc': {'rule_severities': {'pin_to_pin': 'error'}, 'pin_map': [[2]]},
                    'other_settings': {'keep': True}}
        updated = prepare_project(original, self.marker())
        self.assertEqual(updated['erc']['rule_severities'], original['erc']['rule_severities'])
        self.assertEqual(updated['erc']['pin_map'], original['erc']['pin_map'])
        self.assertEqual(updated['other_settings'], original['other_settings'])
        self.assertNotIn('erc_exclusions', original['erc'])
        self.assertEqual(updated['erc']['erc_exclusions'], [[self.marker(), COMMENT]])
        self.assertEqual(prepare_project(updated, self.marker()), updated)

    def test_foreign_exclusions_are_not_overwritten(self):
        for entry in ('legacy marker', ['other marker', 'unrelated rationale']):
            with self.assertRaisesRegex(ValueError, 'Unrelated'):
                prepare_project({'erc': {'erc_exclusions': [entry]}}, self.marker())

    def test_regenerated_owned_marker_can_be_replaced(self):
        old = {'erc': {'erc_exclusions': [['old UUID marker', COMMENT]]}}
        self.assertEqual(prepare_project(old, self.marker())['erc']['erc_exclusions'],
                         [[self.marker(), COMMENT]])

    def test_parser_rejects_unbalanced_source(self):
        with self.assertRaises(ValueError):
            sexpr('(unclosed')

    def exercise_main(self, fail_verification=False):
        with tempfile.TemporaryDirectory(prefix='erc-marker-main-test-') as directory:
            source = Path(directory) / 'test.kicad_sch'
            project = source.with_suffix('.kicad_pro')
            source.write_text(SCHEMATIC)
            original = json.dumps({'erc': {'erc_exclusions': [['stale UUID marker', COMMENT]],
                                           'rule_severities': {'pin_to_pin': 'error'}}})
            project.write_text(original)
            erc_calls = []

            def run(command, **kwargs):
                output = Path(command[command.index('--output') + 1])
                if 'netlist' in command:
                    output.write_text(XML)
                    return
                if not erc_calls:
                    self.assertEqual(json.loads(project.read_text())['erc']['erc_exclusions'], [])
                    report = self.report
                elif len(erc_calls) == 1:
                    report = copy.deepcopy(self.report)
                    report['sheets'][0]['violations'][0]['excluded'] = not fail_verification
                else:
                    report = {'sheets': [{'violations': []}]}
                erc_calls.append(command)
                output.write_text(json.dumps(report))

            with patch.object(exclusions.subprocess, 'check_output', return_value='10.0.6'), \
                    patch.object(exclusions.subprocess, 'run', side_effect=run), \
                    patch('sys.argv', ['apply-erc', '--schematic', str(source)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                if fail_verification:
                    with self.assertRaisesRegex(ValueError, 'Native ERC did not recognize'):
                        exclusions.main()
                    self.assertEqual(project.read_text(), original)
                else:
                    self.assertEqual(exclusions.main(), 0)
                    saved = json.loads(project.read_text())
                    self.assertEqual(saved['erc']['erc_exclusions'], [[self.marker(), COMMENT]])
                    self.assertEqual(saved['erc']['rule_severities'], {'pin_to_pin': 'error'})
                    self.assertEqual(len(erc_calls), 3)

    def test_main_replaces_stale_owned_uuid_only_after_fresh_native_validation(self):
        self.exercise_main()

    def test_main_restores_original_project_if_native_verification_fails(self):
        self.exercise_main(fail_verification=True)


if __name__ == '__main__':
    unittest.main()
