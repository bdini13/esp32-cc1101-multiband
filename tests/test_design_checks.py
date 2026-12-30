#!/usr/bin/env python3
"""Faults that once passed every check, planted in the real design files.

A wrong part angle, a wrong supplier number, a wrong band table, a wrong header
label and copper too close to an antenna are all invisible to ERC and DRC. Run
with KiCad's Python. The project's own files are only read.
"""
import copy
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hardware'))
import audit_design as a
import pcbnew


class DesignCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = str(ROOT / 'hardware/esp32-cc1101-multiband.kicad_pcb')
        cls.parts = a.placements(pcbnew.LoadBoard(cls.path))
        cls.catalogue = a.csv_rows(ROOT / 'hardware/jlcpcb-catalog.csv')
        cls.guide = (ROOT / 'docs/design.md').read_text()
        netlist = ET.parse(ROOT / 'hardware/esp32-cc1101-multiband.xml').getroot()
        cls.nets = {(node.get('ref'), node.get('pin')): net.get('name')
                    for net in netlist.findall('nets/net') for node in net.findall('node')}

    def setUp(self):
        self.sourcing = a.csv_rows(ROOT / 'hardware/sourcing-jlcpcb.csv')

    def errors(self):
        return a.order_errors(self.sourcing, self.catalogue, self.parts)

    def row(self, ref):
        return next(row for row in self.sourcing if ref in row['Designator'].split(','))

    def test_current_design_is_clean(self):
        self.assertEqual(self.errors(), [])
        self.assertEqual(a.band_errors(self.guide, self.nets), [])
        board = pcbnew.LoadBoard(self.path)
        self.assertEqual(a.header_label_errors(board) + a.antenna_errors(board), [])

    def test_every_wrong_turn_of_every_part_is_caught(self):
        basis = {row['LCSC Part #']: row['Basis'] for row in self.catalogue}
        for row in self.sourcing:
            right = row['JLC rotation offset']
            for turn in (90, 180, 270):
                if basis[row['LCSC Part #']] == 'either way' and turn == 180:
                    continue
                with self.subTest(part=row['Designator'], turn=turn):
                    row['JLC rotation offset'] = str((int(right) + turn) % 360)
                    errors = ' '.join(self.errors())
                    for ref in row['Designator'].split(','):
                        self.assertRegex(errors, rf'\b{ref} (is turned|needs no turn)')
            row['JLC rotation offset'] = right

    def test_directional_part_needs_a_drawing(self):
        catalogue = copy.deepcopy(self.catalogue)
        next(row for row in catalogue if row['LCSC Part #'] == 'C29953')['Basis'] = 'plain'
        self.assertEqual(a.order_errors(self.sourcing, catalogue, self.parts),
                         ['U2 has no assembler drawing to check its angle against'])

    def test_wrong_supplier_numbers_are_caught(self):
        right = self.row('U2')['LCSC Part #']
        for number in (self.row('U5')['LCSC Part #'], 'C29954'):
            with self.subTest(number=number):
                self.row('U2')['LCSC Part #'] = number
                self.assertRegex(' '.join(self.errors()), rf'{number} is .*, not CC1101RGPR')
                self.row('U2')['LCSC Part #'] = right

    def test_substitute_needs_a_reason(self):
        self.row('Q1')['Notes'] = ''
        self.assertRegex(' '.join(self.errors()), 'C20526 is not the part in the design')

    def test_wrong_band_table_is_caught(self):
        for right, wrong in (('| 433 MHz | 0 | 0, 1 | 0, 1 |', '| 433 MHz | 0 | 1, 0 | 0, 1 |'),
                             ('| 868/915 MHz | 0 | 1, 1 | 1, 0 |', '| 868/915 MHz | 0 | 1, 1 | 1, 1 |'),
                             ('| 315 MHz | 0 |', '| 315 MHz | 1 |'),
                             ('| 1 | 1, 1 | 1, 1 |', '| 0 | 0, 0 | 0, 0 |'),
                             ('GPIO32, 33', 'GPIO33, 32'), ('| 315 MHz | 0 | 1, 0 | 1, 1 |\n', '')):
            with self.subTest(wrong=wrong):
                self.assertEqual(self.guide.count(right), 1)
                self.assertTrue(a.band_errors(self.guide.replace(right, wrong), self.nets))

    def test_swapped_switch_wiring_is_caught(self):
        nets = {**self.nets, ('U4', '17'): self.nets['U4', '18'], ('U4', '18'): self.nets['U4', '17']}
        self.assertTrue(a.band_errors(self.guide, nets))

    def test_swapped_header_labels_are_caught(self):
        for layer in ('F.Silkscreen', 'B.Silkscreen'):
            with self.subTest(layer=layer):
                board = pcbnew.LoadBoard(self.path)
                labels = {item.GetText(): item for item in board.GetDrawings()
                          if item.Type() == pcbnew.PCB_TEXT_T and board.GetLayerName(item.GetLayer()) == layer
                          and item.GetText() in ('3V3', '5V') and a.mm(item.GetPosition())[0] < 7}
                labels['3V3'].SetText('5V')
                labels['5V'].SetText('3V3')
                self.assertEqual(a.header_label_errors(board),
                                 [f'J3 pin 1 is not labelled 3V3 on {layer}', f'J3 pin 2 is not labelled 5V on {layer}'])

    def test_antenna_faults_are_caught(self):
        def turn(angle):
            def fault(board):
                board.FindFootprintByReference('J2').SetOrientationDegrees(angle)
            return fault

        def track(net, layer, start, end):
            def fault(board):
                item = pcbnew.PCB_TRACK(board)
                item.SetStart(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in start)))
                item.SetEnd(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in end)))
                item.SetWidth(pcbnew.FromMM(.25))
                item.SetLayer(layer)
                item.SetNet(board.FindNet(net))
                board.Add(item)
            return fault

        def antenna_line_on_top(board):
            for item in board.GetTracks():
                if item.GetNetname() == '/RF_SMA' and item.GetLayer() == pcbnew.B_Cu:
                    item.SetLayer(pcbnew.F_Cu)

        def module_lower(board):
            board.FindFootprintByReference('U1').Move(pcbnew.VECTOR2I(0, pcbnew.FromMM(3)))

        board = pcbnew.LoadBoard(self.path)
        x, y = a.mm(next(pad for pad in board.FindFootprintByReference('J2').Pads()
                         if pad.GetNumber() == '1').GetPosition())
        module = a.mm(board.FindFootprintByReference('U1').GetPosition())
        antenna = module[0] - 4, module[1] - 10
        for name, fault, message in (
                ('left', turn(90), 'does not point straight out'), ('down', turn(180), 'does not point straight out'),
                ('right', turn(270), 'does not point straight out'),
                ('antenna line on top', antenna_line_on_top, 'by a short track on the bottom'),
                ('supply under the connector', track('/+3V3_RF', pcbnew.F_Cu, (x - 2, y + 2), (x + 2, y + 2)),
                 r'/\+3V3_RF runs under the metal base'),
                ('module too low', module_lower, 'not at the top edge'),
                ('ground on top', track('/GND', pcbnew.F_Cu, antenna, module), 'under the ESP32 antenna: /GND'),
                ('ground inside', track('/GND', pcbnew.In1_Cu, antenna, module), 'under the ESP32 antenna: /GND')):
            with self.subTest(fault=name):
                board = pcbnew.LoadBoard(self.path)
                fault(board)
                self.assertRegex('; '.join(a.antenna_errors(board)), message)


if __name__ == '__main__':
    unittest.main()
