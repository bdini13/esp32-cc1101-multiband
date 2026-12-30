#!/usr/bin/env python3
"""Faults that once passed every check, planted in the real design files.

A wrong part angle, a wrong supplier number, a wrong band table and a wrong
header label are all invisible to ERC and DRC. Run with KiCad's Python. The
project's own files are only read.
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
        self.assertEqual(a.header_label_errors(pcbnew.LoadBoard(self.path)), [])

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
                          and item.GetText() in ('3V3', '5V') and a.mm(item.GetPosition())[0] < 25}
                labels['3V3'].SetText('5V')
                labels['5V'].SetText('3V3')
                self.assertEqual(a.header_label_errors(board),
                                 [f'J3 pin 1 is not labelled 3V3 on {layer}', f'J3 pin 2 is not labelled 5V on {layer}'])


if __name__ == '__main__':
    unittest.main()
