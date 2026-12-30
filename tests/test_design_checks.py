#!/usr/bin/env python3
"""Faults that once passed every check, planted in the real design files.

A wrong part angle, a wrong supplier number, a wrong band table, a wrong header
label, a capacitor wired the long way round, a data line beside the radio and
copper too close to an antenna are all invisible to ERC and DRC. Run with KiCad's
Python. The project's own files are only read.
"""
import copy
import json
import math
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
        cls.firmware = (ROOT / 'firmware/bringup/src/main.cpp').read_text()
        settings = json.loads((ROOT / 'hardware/esp32-cc1101-multiband.kicad_pro').read_text())['net_settings']
        cls.classes = {entry['pattern']: entry['netclass'] for entry in settings['netclass_patterns']}
        netlist = ET.parse(ROOT / 'hardware/esp32-cc1101-multiband.xml').getroot()
        cls.nets = {(node.get('ref'), node.get('pin')): net.get('name')
                    for net in netlist.findall('nets/net') for node in net.findall('node')}

    def setUp(self):
        self.sourcing = a.csv_rows(ROOT / 'hardware/sourcing-jlcpcb.csv')

    def errors(self):
        return a.order_errors(self.sourcing, self.catalogue, self.parts)

    def track(self, board, net, layer, start, end, width=.2):
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in start)))
        item.SetEnd(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in end)))
        item.SetWidth(pcbnew.FromMM(width))
        item.SetLayer(layer)
        item.SetNet(board.FindNet(net))
        board.Add(item)

    def via(self, board, net, at, drill=.3):
        item = pcbnew.PCB_VIA(board)
        item.SetPosition(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in at)))
        item.SetWidth(pcbnew.FromMM(.5))
        item.SetDrill(pcbnew.FromMM(drill))
        item.SetNet(board.FindNet(net))
        board.Add(item)

    def row(self, ref):
        return next(row for row in self.sourcing if ref in row['Designator'].split(','))

    def test_current_design_is_clean(self):
        self.assertEqual(self.errors(), [])
        self.assertEqual(a.band_errors(self.guide, self.nets), [])
        board = pcbnew.LoadBoard(self.path)
        self.assertEqual(a.header_label_errors(board) + a.antenna_errors(board) + a.bypass_errors(board) +
                         a.noise_errors(board, self.classes) + a.hole_errors(board), [])
        self.assertEqual(a.firmware_errors(self.firmware, self.nets), [])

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

    def test_wrong_firmware_pin_is_caught(self):
        for right, wrong, name in (('kSclk = 18', 'kSclk = 5', 'kSclk'), ('kMosi = 23', 'kMosi = 19', 'kMosi'),
                                   ('kGdo0 = 26', 'kGdo0 = 27', 'kGdo0'), ('kChipSelect = 21', '', 'kChipSelect')):
            with self.subTest(wrong=wrong):
                self.assertEqual(self.firmware.count(right), 1)
                self.assertIn(name, ' '.join(a.firmware_errors(self.firmware.replace(right, wrong), self.nets)))
        nets = {**self.nets, ('R83', '2'): self.nets['R84', '2'], ('R84', '2'): self.nets['R83', '2']}
        self.assertEqual(len(a.firmware_errors(self.firmware, nets)), 2)

    def test_capacitor_wired_the_long_way_round_is_caught(self):
        for pin, ref in (('U8.7', 'C71'), ('U9.8', 'C72'), ('U3.16', 'C60')):
            with self.subTest(pin=pin):
                board = pcbnew.LoadBoard(self.path)
                part, number = pin.split('.')
                pads = {(f.GetReference(), p.GetNumber()): p for f in board.GetFootprints() for p in f.Pads()}
                land = pads[part, number]
                net = land.GetNetname()
                # Every track that leaves the pin now makes a detour of 6 mm to the side.
                for item in list(board.GetTracks()):
                    if item.Type() == pcbnew.PCB_VIA_T or item.GetNetname() != net:
                        continue
                    ends = item.GetStart(), item.GetEnd()
                    if item.IsOnLayer(pcbnew.F_Cu) and any(land.HitTest(end) for end in ends):
                        (ax, ay), (bx, by) = map(a.mm, ends)
                        scale = 6 / math.dist((ax, ay), (bx, by))
                        dx, dy = (ay - by) * scale, (bx - ax) * scale
                        board.Delete(item)
                        corners = (ax, ay), (ax + dx, ay + dy), (bx + dx, by + dy), (bx, by)
                        for start, end in zip(corners, corners[1:]):
                            self.track(board, net, pcbnew.F_Cu, start, end)
                self.assertRegex('; '.join(a.bypass_errors(board)), rf'{pin} reaches {ref} through [0-9]+ mm')

    def test_capacitor_without_ground_is_caught(self):
        board = pcbnew.LoadBoard(self.path)
        pad = next(p for p in board.FindFootprintByReference('C71').Pads() if p.GetNumber() == '2')
        for item in list(board.GetTracks()):
            if item.Type() == pcbnew.PCB_VIA_T and (item.GetPosition() - pad.GetPosition()).EuclideanNorm() < pcbnew.FromMM(1.7):
                board.Delete(item)
        self.assertIn('C71 has no ground via beside it', a.bypass_errors(board))

    def test_data_line_beside_the_radio_is_caught(self):
        x, top, bottom = max(((a.mm(t.GetStart())[0], *sorted((a.mm(t.GetStart())[1], a.mm(t.GetEnd())[1])))
                              for t in pcbnew.LoadBoard(self.path).GetTracks() if t.GetNetname() == '/RF_COMBINED'
                              and t.Type() != pcbnew.PCB_VIA_T and t.GetStart().x == t.GetEnd().x),
                             key=lambda line: line[2] - line[1])
        for away, layer, caught in ((.55, pcbnew.F_Cu, True), (1.0, pcbnew.F_Cu, False), (.55, pcbnew.B_Cu, False)):
            with self.subTest(away=away, layer=layer):
                board = pcbnew.LoadBoard(self.path)
                self.track(board, '/SPI_MOSI', layer, (x - away, top + 1), (x - away, bottom - 1))
                found = '; '.join(a.noise_errors(board, self.classes))
                self.assertEqual('/SPI_MOSI runs' in found and 'of /RF_COMBINED' in found, caught)

    def test_bad_holes_are_caught(self):
        def small(board):
            self.via(board, '/GND', (12, 88), drill=.2)

        def beside_land(board):
            pad = next(p for p in board.FindFootprintByReference('C71').Pads() if p.GetNumber() == '2')
            x, y = a.mm(pad.GetPosition())
            self.via(board, '/GND', (x + a.mm(pad.GetSize())[0] / 2 + .2, y))

        def many(board):
            for step in range(10):
                self.via(board, '/GND', (11 + step * .6, 88))

        for fault, message in ((small, 'smaller than 0.3 mm'), (beside_land, 'solder land of C71.2'), (many, 'more than 378')):
            with self.subTest(fault=fault.__name__):
                board = pcbnew.LoadBoard(self.path)
                fault(board)
                self.assertIn(message, '; '.join(a.hole_errors(board)))

    def test_filter_values_are_read_as_simulated(self):
        for text, value in (('22nH 2%', 22), ('1.2pF C0G', 1.2), ('DNP', 0), ('0R', 0), ('22uH 2%', None), ('10k', None)):
            with self.subTest(text=text):
                self.assertEqual(a.simulated_value(text), value)

    def test_antenna_faults_are_caught(self):
        def turn(angle):
            def fault(board):
                board.FindFootprintByReference('J2').SetOrientationDegrees(angle)
            return fault

        def track(*where):
            return lambda board: self.track(board, *where)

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
