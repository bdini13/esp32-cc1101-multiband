#!/usr/bin/env python3
"""Board-specific checks that ERC and DRC cannot make; not RF validation.

Run with KiCad's bundled Python after changing the schematic, PCB or BOM.
Checks the generated files, not just the generator's intended assignments.
"""
import csv
import argparse
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tools'), str(HERE.parent / 'simulation')]
from export_manufacturing import jlc_rotation  # The function that writes the order file.
from rf_chain import FITTED  # The filter values that were simulated.
from route_metrics import Network

TWO_EQUAL_ENDS = {'R', 'C', 'L', 'F', 'FB'}
HEADER_LABELS = ('3V3', '5V', 'GND', '13', '14', '15', '5', '22', '34', '35')
SMA_BASE = 3.0  # Half the side of J2's metal base, which sits flat on the board.
ADJUSTED = {'J1', 'J3'}  # Edited copies of KiCad's footprints; the rest must match a library.
# ESP32-WROOM-32E data sheet, pin definitions: module pad -> GPIO.
MODULE_GPIOS = {'6': 34, '7': 35, '8': 32, '9': 33, '10': 25, '11': 26, '12': 27, '13': 14, '14': 12, '16': 13,
                '23': 15, '24': 2, '25': 0, '26': 4, '27': 16, '28': 17, '29': 5, '30': 18, '31': 19, '33': 21,
                '34': 3, '35': 1, '36': 22, '37': 23}
# CC1101 data sheet, pinout table: name of the pin number in the firmware -> pad it must reach.
RADIO_PADS = {'kSclk': '1', 'kMiso': '2', 'kMosi': '20', 'kChipSelect': '7', 'kGdo0': '6', 'kGdo2': '3'}
SERIES_RESISTORS = ('R82', 'R83', 'R84')
# PE42442 data sheet, tables 5 and 7, V3 low: (V1, V2) -> pad of the port that is on.
SWITCH_PORTS = {(1, 0): '14', (0, 1): '11', (1, 1): '8', (0, 0): '5'}
# Supply pin -> its bypass capacitors.
BYPASS = {'U1.2': ('C11', 'C12'), 'U2.4': ('C21',), 'U2.5': ('C30',), 'U2.9': ('C22',), 'U2.11': ('C23',),
          'U2.14': ('C24',), 'U2.15': ('C25',), 'U2.18': ('C26',), 'U3.16': ('C60',), 'U4.16': ('C61',),
          'U5.5': ('C4',), 'U5.6': ('C6', 'C3'), 'U5.7': ('C7', 'C9'), 'U6.3': ('C76', 'C1'), 'U7.1': ('C75',),
          'U8.3': ('C74',), 'U8.7': ('C71',), 'U9.8': ('C72',), 'U10.1': ('C73',), 'U11.6': ('C10',)}
DATA_LINE = re.compile('/(SPI_|UART_|USB_D|EXP_|CC1101_(CSN|GDO)|BUCK_)')
THERMAL_PADS = {('U2', '21'), ('U3', '25'), ('U4', '25'), ('U5', '25')}
# JLCPCB adds a fee for holes under 0.3 mm and for more than 150,000 holes per square metre.
MIN_HOLE, MAX_HOLES = 0.3, int(0.028 * 0.090 * 150_000)


def csv_rows(path):
    with path.open(newline='') as source:
        return list(csv.DictReader(source))


def mm(position):
    return pcbnew.ToMM(position.x), pcbnew.ToMM(position.y)


def placements(board):
    """Side, angle and pad positions of every part; a repeated pad number is averaged.

    "body" is the middle of the part's outline, for parts whose pads look the same
    from every side.
    """
    parts = {}
    for footprint in board.GetFootprints():
        pads = {}
        for item in footprint.Pads():
            pads.setdefault(item.GetNumber(), []).append(mm(item.GetPosition()))
        outline = [item.GetBoundingBox() for item in footprint.GraphicalItems()
                   if item.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and item.Type() == pcbnew.PCB_SHAPE_T]
        if outline:
            pads['body'] = [((min(b.GetLeft() for b in outline) + max(b.GetRight() for b in outline)) / 2e6,
                             (min(b.GetTop() for b in outline) + max(b.GetBottom() for b in outline)) / 2e6)]
        parts[footprint.GetReference()] = {
            'side': 'bottom' if footprint.IsFlipped() else 'top',
            'angle': footprint.GetOrientationDegrees(),
            'pads': {number: [sum(axis) / len(axis) for axis in zip(*points)]
                     for number, points in pads.items()}}
    return parts


def turn_error(record, part, angle):
    """Distance in mm by which a placement angle puts pad B in the wrong place.

    jlcpcb-catalog.csv holds two pads of the assembler's own drawing of each part
    number at angle 0, X right and Y down. JLCPCB turns that drawing counter-
    clockwise, seen from the side the part is on. Pad B must then lie in the same
    direction from pad A as it does on this board.
    """
    turn = math.radians(angle)
    x, y = (float(record['B ' + axis]) - float(record['A ' + axis]) for axis in 'xy')
    drawing = x * math.cos(turn) + y * math.sin(turn), y * math.cos(turn) - x * math.sin(turn)
    a, b = (part['pads'][record[name]] for name in ('Pad A', 'Pad B'))
    ours = (a[0] - b[0] if part['side'] == 'bottom' else b[0] - a[0]), b[1] - a[1]
    return math.dist(drawing, ours)


def order_errors(sourcing, catalogue, parts):
    """Wrong part numbers and wrong angles in the JLCPCB order list."""
    errors = []
    records = {row['LCSC Part #']: row for row in catalogue}
    if len(records) != len(catalogue):
        errors.append('The catalogue lists a part number twice')
    if set(records) != {row['LCSC Part #'] for row in sourcing}:
        errors.append('Order list and catalogue do not hold the same part numbers')
    for row in sourcing:
        number, record = row['LCSC Part #'], records.get(row['LCSC Part #'], {})
        if record.get('Catalogue name') != row['Order MPN']:
            errors.append(f"{number} is {record.get('Catalogue name', 'not in the catalogue')}, not {row['Order MPN']}")
        if row['Order MPN'] != row['BOM MPN'] and not row['Notes'].strip():
            errors.append(f"{number} is not the part in the design and has no note saying why")
        basis = record.get('Basis')
        for ref in (name.strip() for name in row['Designator'].split(',')):
            part, offset = parts[ref], row['JLC rotation offset']
            if basis == 'plain' and re.match('[A-Z]+', ref)[0] in TWO_EQUAL_ENDS:
                if offset != '0':
                    errors.append(f'{ref} needs no turn, but the order list gives {offset}')
            elif basis in ('exact', 'family', 'either way'):
                angle = float(jlc_rotation(str(part['angle']), part['side'], offset))
                turns = (angle, angle + 180) if basis == 'either way' else (angle,)
                if min(turn_error(record, part, turn) for turn in turns) > 0.15:
                    errors.append(f'{ref} is turned the wrong way in the order list')
            else:
                errors.append(f'{ref} has no assembler drawing to check its angle against')
    return errors


def band_errors(guide, nets):
    """The band table in docs/design.md, traced through ESP32, wiring and switches."""
    table = [[cell.strip() for cell in line.strip().strip('|').split('|')]
             for line in guide.splitlines() if re.match(r'\| (Path|All isolated|[0-9/]+ MHz)', line)]
    if [row[0].split()[0] for row in table] != ['Path', 'All', '315', '433', '868/915']:
        return ['Band table in docs/design.md is missing or has other rows']
    columns = [[int(pin) for pin in re.findall(r'[0-9]+', cell)] for cell in table[0][1:]]
    gpio = {nets.get(('U1', pad)): number for pad, number in MODULE_GPIOS.items()}
    errors = []
    for path, *cells in table[1:]:
        level = {pin: int(value) for pins, cell in zip(columns, cells)
                 for pin, value in zip(pins, re.findall('[01]', cell))}
        for switch in ('U3', 'U4'):
            v1, v2, v3 = (level.get(gpio.get(nets.get((switch, pin)))) for pin in ('17', '18', '19'))
            port = None if v3 == 1 and (v1 or v2) else SWITCH_PORTS.get((v1, v2))
            wanted = None if path.startswith('All') else path.split('/')[0].split()[0]
            if v3 is None or (wanted is None) != (port is None) or (
                    wanted and wanted not in nets.get((switch, port), '')):
                errors.append(f'Band table row "{path}" does not select that path in {switch}')
    return errors


def firmware_errors(source, nets):
    """Radio pin numbers in the firmware, traced through the wiring to the CC1101."""
    pads = {number: pad for pad, number in MODULE_GPIOS.items()}
    beyond = {nets[ref, '1']: nets[ref, '2'] for ref in SERIES_RESISTORS}
    errors = []
    for name, target in RADIO_PADS.items():
        number = re.search(rf'\b{name} = ([0-9]+)', source)
        net = nets.get(('U1', pads.get(int(number[1]) if number else None)))
        if net is None or beyond.get(net, net) != nets['U2', target]:
            errors.append(f'Firmware pin {name} does not reach CC1101 pin {target}')
    return errors


def bypass_errors(board, reach=4., ground=1.6):
    """Capacitors wired the long way round.

    ERC, DRC and a straight-line distance all accept a capacitor that sits beside
    its pin but is joined to it at the far end of the board.
    """
    pads = {f'{f.GetReference()}.{p.GetNumber()}': p for f in board.GetFootprints() for p in f.Pads()}
    vias = [mm(v.GetPosition()) for v in board.GetTracks()
            if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == '/GND']
    errors, copper = [], {}
    for pin, capacitors in BYPASS.items():
        net = pads[pin].GetNetname()
        copper.setdefault(net, Network(board, net))
        for ref in capacitors:
            try:
                length = sum(part.get('length_mm', 0) for part in copper[net].path(pin, ref + '.1')[1])
            except RuntimeError:
                length = math.inf
            if length > reach:
                errors.append(f'{pin} reaches {ref} through {length:.0f} mm of copper')
            if min(math.dist(mm(pads[ref + '.2'].GetPosition()), via) for via in vias) > ground:
                errors.append(f'{ref} has no ground via beside it')
    return errors


def noise_errors(board, classes, gap=.6, length=2.):
    """Data lines that run beside radio or crystal copper on the same layer.

    DRC accepts 0.15 to 0.2 mm, which prevents a short circuit but not interference.
    Close to the CC1101 its own pin spacing leaves less, so a short stretch is allowed.
    """
    quiet = {net for net, name in classes.items() if name in ('RF_LOCAL', 'ANALOG_LOCAL')}
    lines = [t for t in board.GetTracks() if DATA_LINE.match(t.GetNetname())]
    errors = []
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        copper = {}
        for item in [*board.GetTracks(), *board.GetPads()]:
            if item.GetNetname() in quiet and item.IsOnLayer(layer):
                copper.setdefault(item.GetNetname(), []).append(item)
        for name, items in copper.items():
            near = {}
            for line in lines:
                if not line.IsOnLayer(layer):
                    continue
                via = line.Type() == pcbnew.PCB_VIA_T
                half = (line.GetWidth(layer) if via else line.GetWidth()) // 2
                zone = pcbnew.SHAPE_POLY_SET()
                box = line.GetBoundingBox()
                box.Inflate(pcbnew.FromMM(gap))
                for item in items:
                    if item.GetBoundingBox().Intersects(box):
                        item.TransformShapeToPolygon(zone, layer, pcbnew.FromMM(gap) + half, 5000, pcbnew.ERROR_OUTSIDE)
                if not zone.OutlineCount():
                    continue
                start, end = line.GetStart(), line.GetEnd()
                steps = max(1, round(pcbnew.ToMM((end - start).EuclideanNorm()) / .05))
                inside = sum(zone.Contains(pcbnew.VECTOR2I(start.x + (end.x - start.x) * k // steps,
                                                           start.y + (end.y - start.y) * k // steps))
                             for k in range(steps + 1))
                near[line.GetNetname()] = near.get(line.GetNetname(), 0) + inside * .05
            errors += [f'{net} runs {run:.1f} mm within {gap} mm of {name}' for net, run in near.items() if run > length]
    return errors


def hole_errors(board, gap=.1):
    """Small or too many holes cost extra; a hole beside a solder land can draw the solder away."""
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes = [v.GetDrillValue() for v in vias]
    holes += [min(p.GetDrillSize()) for p in board.GetPads() if p.GetDrillSize().x]
    errors = [] if pcbnew.ToMM(min(holes)) >= MIN_HOLE else [f'A hole is smaller than {MIN_HOLE} mm']
    if len(holes) > MAX_HOLES:
        errors.append(f'{len(holes)} holes, more than {MAX_HOLES}')
    for pad in board.GetPads():
        name = pad.GetParentFootprint().GetReference(), pad.GetNumber()
        if pad.GetDrillSize().x or name in THERMAL_PADS:
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if pad.IsOnLayer(layer):
                shape = pad.GetEffectiveShape(layer)
                errors += [f'A via hole is within {gap} mm of the solder land of {".".join(name)}' for v in vias
                           if shape.Collide(v.GetPosition(), v.GetDrillValue() // 2 + pcbnew.FromMM(gap))]
    return errors


def simulated_value(text):
    """'22nH 2%' -> 22.0. An empty place (DNP) and a 0 ohm link are 0, as in the simulation."""
    value = re.match('([0-9.]+)(nH|pF) ', text)
    return float(value[1]) if value else {'DNP': 0, '0R': 0}.get(text)


def header_label_errors(board):
    """The name printed nearest to each J3 pin, on each side, must be that pin's."""
    pins = placements(board)['J3']['pads']
    texts = [(board.GetLayerName(item.GetLayer()), item.GetText(), mm(item.GetPosition()))
             for item in board.GetDrawings() if item.Type() == pcbnew.PCB_TEXT_T]
    errors = []
    for side in ('F.Silkscreen', 'B.Silkscreen'):
        for number, name in enumerate(HEADER_LABELS, 1):
            x, y = pins[str(number)]
            near = [(abs(at[1] - y), text) for layer, text, at in texts
                    if layer == side and text in HEADER_LABELS and abs(at[0] - x) < 4]
            distance, nearest = min(near, default=(9, ''))
            if distance > 0.6 or nearest != name:
                errors.append(f'J3 pin {number} is not labelled {name} on {side}')
    return errors


def antenna_errors(board):
    """Both antennas: the SMA connector's direction and base, and the Wi-Fi antenna's clear area."""
    errors, parts = [], placements(board)
    pin, body = parts['J2']['pads']['1'], parts['J2']['pads']['body']
    if abs(body[0] - pin[0]) > 0.01 or not 4 < pin[1] - body[1] < 4.5 or not 3.5 < pin[1] < 4.5:
        errors.append('The SMA connector does not point straight out of the top edge')
    tracks = [item for item in board.GetTracks()]
    for item in tracks:
        half = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu) if item.Type() == pcbnew.PCB_VIA_T else item.GetWidth()) / 2
        (ax, ay), (bx, by) = mm(item.GetStart()), mm(item.GetEnd())
        reach = SMA_BASE + 0.2 + half
        if (item.IsOnLayer(pcbnew.F_Cu) and item.GetNetname() != '/GND'
                and max(ax, bx) > pin[0] - reach and min(ax, bx) < pin[0] + reach
                and max(ay, by) > pin[1] - reach and min(ay, by) < pin[1] + reach):
            errors.append(f'{item.GetNetname()} runs under the metal base of the SMA connector')
    hop = [item for item in tracks if item.GetNetname() == '/RF_SMA' and item.GetLayer() == pcbnew.B_Cu]
    if not 3 < sum(pcbnew.ToMM(item.GetLength()) for item in hop) < 5:
        errors.append('The antenna line does not leave the SMA pin by a short track on the bottom')
    # Module data sheet: the antenna takes the top 6.2 mm of the 18 mm wide module.
    module = next(f for f in board.GetFootprints() if f.GetReference() == 'U1')
    mx, my = mm(module.GetPosition())
    top = my - 12.75
    if module.GetOrientationDegrees() or not 0 <= top <= 0.5:
        errors.append('The ESP32 antenna is not at the top edge')
    clear = [pcbnew.VECTOR2I(pcbnew.FromMM(mx + step_x / 4), pcbnew.FromMM(top + step_y / 4))
             for step_x in range(-36, 37) for step_y in range(26)]
    area = pcbnew.BOX2I(clear[0], clear[-1] - clear[0])
    copper = {f'{item.GetNetname()} track' for item in tracks
              if item.GetBoundingBox().Intersects(area) and any(item.HitTest(point) for point in clear)}
    copper |= {f'{zone.GetNetname()} area' for zone in board.Zones() if not zone.GetIsRuleArea()
               for layer in zone.GetLayerSet().Seq() if any(zone.HitTestFilledArea(layer, point) for point in clear)}
    errors += [f'Copper under the ESP32 antenna: {name}' for name in sorted(copper)]
    return errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata',type=Path,default=HERE/'design-revision.json')
    parser.add_argument('--board',type=Path,help='Default: the board named in the design metadata')
    parser.add_argument('--netlist',type=Path,default=HERE/'esp32-cc1101-multiband.xml',
                        help='Fresh CLI-exported XML is required for release preflight')
    parser.add_argument('--bom',type=Path,default=HERE/'bom.csv')
    parser.add_argument('--output',type=Path,help='Optional JSON report')
    args=parser.parse_args()
    metadata = json.loads(args.metadata.read_text())
    if metadata.get('schema_version') != 1 or metadata.get('revision') != 'A7':
        raise ValueError('These checks describe revision A7; update them with the design')
    board_path = args.board or args.metadata.parent / metadata['board']
    if not board_path.is_file():
        raise ValueError('Board file is missing: ' + str(board_path))
    root = ET.parse(args.netlist).getroot()
    board = pcbnew.LoadBoard(str(board_path))
    all_footprints = list(board.GetFootprints())
    footprints = {f.GetReference(): f for f in all_footprints}
    comps = {c.attrib["ref"]: c for c in root.findall("components/comp")
             if c.findtext("footprint", "")}
    nets = {}
    for net in root.findall("nets/net"):
        for node in net.findall("node"):
            nets[(node.attrib["ref"], node.attrib["pin"])] = net.attrib["name"]
    checks = []
    measurements = {}

    def check(condition, description):
        checks.append({"check": description, "pass": bool(condition)})

    def net_is(ref, pin, expected):
        check(nets.get((ref, str(pin))) == "/" + expected,
              f"{ref}.{pin} -> {expected}")

    def pad(ref, pin):
        return next(p for p in footprints[ref].Pads() if p.GetNumber() == str(pin))

    def xy(item):
        pos = item.GetPosition()
        return pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)

    def distance(a, b):
        ax, ay = xy(a)
        bx, by = xy(b)
        return math.hypot(ax - bx, ay - by)

    def value_is(ref, expected):
        check(comps.get(ref) is not None and comps[ref].findtext('value') == expected,
              f'{ref} value is {expected}')

    check(len(footprints) == len(all_footprints), 'PCB references are unique')

    for pin in (4, 9, 11, 14, 15, 18):
        net_is("U2", pin, "+3V3_RF")
    for pin in (16, 19, 21):
        net_is("U2", pin, "GND")
    net_is("U2", 5, "CC1101_DCOUPL")
    for pin in (5, 6):
        net_is("U5", pin, "+3V3_USB")
    net_is("U5", 7, "VBUS_PROTECTED")
    net_is("U5", 20, "UART_RX_USB")
    net_is("U5", 21, "UART_TX_USB")
    net_is("U5", 8, "USB_VBUS_SENSE")
    net_is("U5", 19, "AUTO_RTS_N")
    net_is("U5", 23, "AUTO_DTR_N")
    for ref, p1, p2, value in (
        ("R5", "VBUS_PROTECTED", "USB_VBUS_SENSE", "22.1k 1%"),
        ("R6", "USB_VBUS_SENSE", "GND", "47.5k 1%"),
    ):
        net_is(ref, 1, p1)
        net_is(ref, 2, p2)
        check(comps[ref].findtext("value") == value, f"{ref} divider value {value}")
    for ref, positive in (("D3", "STATUS_LED_A"), ("D4", "POWER_LED_A")):
        net_is(ref, 1, "GND")
        net_is(ref, 2, positive)
    net_is("D2", 1, "VBUS_PROTECTED")
    net_is("D2", 2, "GND")
    check(comps["D2"].findtext("footprint") == "Diode_SMD:D_SOD-882",
          "PESD5V0S1UL uses SOD-882")
    check(comps["U6"].findtext("value") == "AP63203WU-7",
          "Regulator is fixed 3.3 V AP63203")
    for pin, net in ((1, "+3V3"), (2, "VBUS_SWITCHED"), (3, "VBUS_SWITCHED"),
                     (4,"GND"),(5,"BUCK_SW"),(6,"BUCK_BST")):
        net_is("U6", pin, net)
    check(comps["U6"].findtext("footprint") == "ESP32_CC1101_RF:Diodes_TSOT26",
          "Buck uses manufacturer TSOT26 land pattern")
    for ref, pins in {
        'U7': {1:'VBUS_PROTECTED',2:'GND',3:'MAIN_POWER_EN',4:'POWER_SLEW',5:'MAIN_5V_SLEW',6:'MAIN_5V_SLEW'},
        'U1': {1:'GND',2:'+3V3',3:'ESP_EN_PIN',15:'GND',25:'ESP_IO0',34:'UART_RX_ESP',35:'UART_TX_PIN',38:'GND',39:'GND'},
        'R14': {1:'ESP_EN',2:'ESP_EN_PIN'}, 'C15': {1:'ESP_EN_PIN',2:'GND'},
        'R82': {1:'UART_TX_PIN',2:'UART_TX_ESP'}, 'R83': {1:'SPI_SCLK_PIN',2:'SPI_SCLK'}, 'R84': {1:'SPI_MOSI_PIN',2:'SPI_MOSI'},
        'U8': {1:'UART_TX_ESP',2:'GND',3:'+3V3_USB',4:'UART_RX_USB',5:'UART_TX_USB',6:'ESP_EN',7:'+3V3',8:'UART_RX_ESP'},
        'U9': {1:'GND',2:'AUTO_DTR_N',3:'AUTO_RTS_MAIN_N',4:'GND',5:'AUTO_RTS_N',6:'AUTO_DTR_MAIN_N',7:'GND',8:'+3V3'},
        'U10': {1:'MAIN_5V_SLEW',2:'GND',3:'VBUS_SWITCHED',4:'GND',5:'GND',6:'VBUS_SWITCHED'},
        'U11': {1:'ESP_EN',2:'GND',3:'ESP_RESET_REQUEST_N',5:'+3V3',6:'+3V3'},
        'Q1': {1:'AUTO_Q1_BASE',2:'AUTO_RTS_MAIN_N',3:'ESP_RESET_REQUEST_N'},
        'Q2': {1:'AUTO_Q2_BASE',2:'AUTO_DTR_MAIN_N',3:'ESP_IO0'},
        'R10': {1:'ESP_EN',2:'+3V3'}, 'R11': {1:'ESP_IO0',2:'+3V3'},
        'R20': {1:'AUTO_DTR_MAIN_N',2:'AUTO_Q1_BASE'},
        'R21': {1:'AUTO_RTS_MAIN_N',2:'AUTO_Q2_BASE'},
        'R72': {1:'AUTO_DTR_MAIN_N',2:'+3V3'},
        'R73': {1:'AUTO_RTS_MAIN_N',2:'+3V3'},
        'R74': {1:'ESP_RESET_REQUEST_N',2:'+3V3'},
        'R76': {1:'UART_RX_USB',2:'+3V3_USB'},
        'R77': {1:'UART_RX_ESP',2:'+3V3'},
        'SW1': {1:'ESP_RESET_REQUEST_N',2:'GND'},
        'SW2': {1:'ESP_IO0',2:'GND'},
        'R79': {1:'VBUS_PROTECTED',2:'VBUS_DAMP'}, 'C77': {1:'VBUS_DAMP',2:'GND'},
        'C78': {1:'VBUS_DAMP',2:'GND'},
        'R62': {1:'RF_SMA',2:'GND'}, 'D5': {1:'RF_SMA',2:'GND'},
        'R80': {1:'EXP_GPIO13',2:'+3V3'}, 'R81': {1:'EXP_GPIO22',2:'+3V3'},
        'J3': {1:'+3V3',2:'VBUS_PROTECTED',3:'GND',4:'EXP_GPIO13',5:'EXP_GPIO14',
               6:'EXP_GPIO15',7:'EXP_GPIO5',8:'EXP_GPIO22',9:'EXP_GPIO34',10:'EXP_GPIO35'},
        'J5': {1:'GND',2:'+3V3',3:'EXP_GPIO13',4:'EXP_GPIO22','MP':'GND'},
        'L1': {1:'BUCK_SW',2:'+3V3'}, 'C14': {1:'BUCK_BST',2:'BUCK_SW'},
        'C70': {1:'POWER_SLEW',2:'GND'},
        'R71': {1:'MAIN_POWER_EN',2:'GND'}, 'R78': {1:'+3V3_USB',2:'MAIN_POWER_EN'},
        'C76': {1:'VBUS_SWITCHED',2:'GND'},
        'C1': {1:'VBUS_SWITCHED',2:'GND'},
        'C73': {1:'MAIN_5V_SLEW',2:'GND'},
        'C74': {1:'+3V3_USB',2:'GND'},
        'C75': {1:'VBUS_PROTECTED',2:'GND'},
        'C62': {1:'RF_FEED',2:'RF_SMA'},
    }.items():
        for pin, net in pins.items(): net_is(ref,pin,net)
    for net, expected_nodes in {
        '/AUTO_DTR_N': {('U5','23'),('U9','2')},
        '/AUTO_RTS_N': {('U5','19'),('U9','5')},
    }.items():
        check({node for node,name in nets.items() if name == net} == expected_nodes,
              net+' crosses domains only into U9 input; no raw handshake path to transistor')
    ct_net = nets.get(('U11','4'), '')
    check(ct_net.startswith('unconnected-') and
          {node for node,name in nets.items() if name == ct_net} == {('U11','4')},
          'U11 CT is explicitly unconnected for 12..28ms delay')
    check(not any(ref.startswith('C') and name == '/ESP_EN' for (ref,pin),name in nets.items()),
          'No capacitor directly on ESP_EN: C15 sits behind R14, which keeps its discharge within the 5 mA of U11')
    faults = firmware_errors((HERE.parent / 'firmware/bringup/src/main.cpp').read_text(), nets)
    check(not faults, '; '.join(faults) or 'Every radio pin number in the firmware reaches the right CC1101 pin')
    for number, name in enumerate(HEADER_LABELS, 1):
        if name.isdigit():
            check(nets.get(('J3', str(number))) in {nets.get(('U1', p)) for p, gpio in MODULE_GPIOS.items() if gpio == int(name)},
                  f'J3 pin {number} is GPIO{name} of the ESP32')
    for ref, expected in {
        'U8':'TXU0202DCUR', 'U9':'SN74LVC2G125DCTR',
        'U10':'LM66100DCKR', 'U11':'TPS3808G33DBVR',
        'Q1':'MMBT3904-7-F', 'Q2':'MMBT3904-7-F',
        'C10':'100nF', 'C72':'100nF', 'C73':'100nF', 'C74':'100nF', 'C75':'1uF',
        'R72':'10k', 'R73':'10k', 'R11':'1k', 'R74':'1k', 'R76':'100k', 'R77':'100k',
        'R14':'1k', 'C15':'10nF', 'R82':'330R 1%', 'R83':'49.9R 1%', 'R84':'49.9R 1%',
        'C40':'100pF C0G', 'C41':'100pF C0G', 'C62':'100pF C0G', 'R62':'100k', 'R79':'0.47R 1%', 'R80':'4.7k', 'R81':'4.7k', 'D5':'PESD5V0F1BL',
    }.items():
        value_is(ref, expected)
    check({ref for ref in comps if re.fullmatch('[CL][45][0-9]', ref)} == {'C40', 'C41', *FITTED},
          'The radio simulation covers every matching and filter part')
    wrong = [ref for ref, value in FITTED.items() if simulated_value(comps[ref].findtext('value')) != value]
    check(not wrong, 'Not the simulated value: ' + ', '.join(wrong) if wrong else
          'Every matching and filter part has the value that was simulated')
    for ref in ('C1','C2','C13','C77','C78'):
        check(comps[ref].findtext('value') == '22uF 25V' and
              comps[ref].findtext('footprint') == 'Capacitor_SMD:C_1206_3216Metric',
              ref+' high-voltage 1206 capacitor selected for DC-bias margin')
    for ref, signal in [('R31','RF_SW0'),('R32','RF_SW1'),('R33','RF_DISABLE'),
                        ('R34','RF_OUT0'),('R35','RF_OUT1'),('R36','CC1101_CSN')]:
        check({nets.get((ref,'1')),nets.get((ref,'2'))} == {'/'+signal,'/+3V3_RF'},
              ref+' pulls '+signal+' HIGH at reset')
        check(comps[ref].findtext('value') == '10k pullup', ref+' uses 10k, not weak 100k pullup')

    for ref in ("U3", "U4"):
        for pin, net in ((16, "+3V3_RF"), (17, "RF_SW0" if ref=='U3' else 'RF_OUT0'),
                         (18, "RF_SW1" if ref=='U3' else 'RF_OUT1'), (19,'RF_DISABLE'), (20,'GND'),(25,'GND')):
            net_is(ref, pin, net)
        check(comps[ref].findtext('value') == 'PE42442A-Z',ref+' 30 MHz-6 GHz specified switch')
    for ref,pins in {'U3':{14:'RF_315_IN',11:'RF_433_IN',8:'RF_868_915_IN',22:'RF_SWITCH_IN'},
                     'U4':{8:'RF_315_OUT',11:'RF_433_OUT',14:'RF868_B',22:'RF_COMBINED'}}.items():
        for pin,net in pins.items(): net_is(ref,pin,net)
    for ref in ("C3", "C4", "C6", "C8", "C7", "C9", "C10", "C11", "C12", "C71", "C72"):
        net_is(ref, 1, "+3V3_USB" if ref in ('C3','C4','C6','C8') else
               'VBUS_PROTECTED' if ref in ('C7','C9') else '+3V3')
        net_is(ref, 2, "GND")
    check('DNP' in comps['C8'].findtext('value'),'C8 omitted to limit attach-time capacitance')
    for ref in ("C21", "C22", "C23", "C24", "C25", "C26", "C60", "C61"):
        net_is(ref, 1, "+3V3_RF")
        net_is(ref, 2, "GND")

    # Component-to-pin distances are placement checks; bypass_errors measures the copper.
    for ic, pin, cap, limit in (
        ("U1", 2, "C11", 3.0), ("U1", 2, "C12", 3.0),
        ("U2", 4, "C21", 3.5), ("U2", 9, "C22", 3.5),
        ("U2", 11, "C23", 3.5), ("U2", 14, "C24", 3.5),
        ("U2", 15, "C25", 3.5), ("U2", 18, "C26", 3.5),
        ("U3", 16, "C60", 2.5), ("U4", 16, "C61", 2.5),
        ("U5", 5, "C4", 2.5), ("U5", 6, "C6", 2.5),
        ("U5", 7, "C7", 2.5), ("U5", 7, "C9", 3.5),
        ("U5", 6, "C3", 3.5),
        ("U7", 1, "C75", 3.0),
        ("U8", 7, "C71", 3.0), ("U8", 3, "C74", 3.0),
        ("U9", 8, "C72", 3.0),
        ("U10", 1, "C73", 3.0), ("U11", 6, "C10", 3.0),
    ):
        d = distance(pad(ic, pin), pad(cap, 1))
        key = f"{ic}.{pin}_to_{cap}.1_mm"
        measurements[key] = round(d, 3)
        check(d <= limit, f"{key} <= {limit}")
    for crystal_pin, net in ((1, "CC1101_XOSC_Q1"), (3, "CC1101_XOSC_Q2"), (2, "GND"), (4, "GND")):
        net_is("Y1", crystal_pin, net)
    check(comps["Y1"].findtext("footprint") == "ESP32_CC1101_RF:Abracon_ABM8_4Pin_3.2x2.5mm",
          "ABM8 uses manufacturer four-pad footprint")
    for ref in ("C31", "C32"):
        check(comps[ref].findtext("value") == "15pF C0G", f"{ref} initial 10 pF crystal load assumption")
    # 3.5 mm center distance accommodates the selected 3225 crystal; final
    # routed lengths and oscillator startup remain separate release gates.
    for pin, crystal_pin in ((8, 1), (10, 3)):
        d = distance(pad("U2", pin), pad("Y1", crystal_pin))
        measurements[f"U2.{pin}_to_Y1.{crystal_pin}_mm"] = round(d, 3)
        check(d < 3.5, f"CC1101 crystal pin {pin} within 3.5 mm")
    bx, by = xy(footprints["B1"])
    check(not footprints["B1"].IsFlipped(), "Balun is on the top, as in the data sheet's top view")
    turn = math.radians(footprints["B1"].GetOrientationDegrees())
    for pin, x, y in ((1, .65, -.49), (2, 0, -.49), (3, -.65, -.49),
                      (4, -.65, .49), (5, 0, .49), (6, .65, .49)):
        px, py = xy(pad("B1", pin))
        check(abs(px - bx - x * math.cos(turn) - y * math.sin(turn)) < .001 and
              abs(py - by + x * math.sin(turn) - y * math.cos(turn)) < .001,
              f"Balun pin {pin} manufacturer TOP-view location")
    for pin, net in ((1, "BALUN_50R"), (2, "GND"), (3, "BAL_N"), (4, "BAL_P")):
        net_is("B1", pin, net)
    usb = footprints["J1"]
    _, uy = xy(usb)
    check(comps["J1"].findtext("footprint") == "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
          "HRO TYPE-C-31-M-12 connector footprint")
    edges = [mm(end) for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts
             for end in (item.GetStart(), item.GetEnd())]
    outline = {(round(x, 3), round(y, 3)) for x, y in edges}
    check(outline == {(0, 0), (28, 0), (28, 90), (0, 90)}, 'Board outline is 28 x 90 mm')
    check(abs(usb.GetOrientationDegrees()) < .001 and abs(uy - 86.35) < .001,
          "HRO connector mouth at the bottom edge, opening faces down")
    check(all(xy(p)[1] < uy for p in usb.Pads() if p.GetNumber().startswith(("A", "B"))),
          "USB signal pad row is inside PCB")
    faults = antenna_errors(board)
    check(not faults, '; '.join(faults) or
          'Antennas: SMA points out of the top edge with only ground under its base; no copper under the ESP32 antenna')
    check(board.GetCopperLayerCount() == 4, "Four copper layers")
    check(xy(pad('C42',1))[0] < xy(pad('C42',2))[0],
          'RF_N bridge pad lies left of RF_P: no differential crossover')
    copper_zones = [z for z in board.Zones() if not z.GetIsRuleArea()]
    zone_layers = sorted(board.GetLayerName(z.GetFirstLayer()) for z in copper_zones)
    check(zone_layers == ['B.Cu', 'F.Cu', 'F.Cu', 'In1.Cu', 'In2.Cu'] and
          all(z.GetNetname() == "/GND" for z in copper_zones),
          "Ground zones: In1.Cu, In2.Cu, B.Cu, F.Cu buck area and F.Cu RF area")

    # DRC and net parity both pass with a badly grounded RF switch or an
    # open via in a solder land, so check the geometry explicitly.
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    for ref, pin, wanted in (('U2', 21, 5), ('U3', 25, 9), ('U4', 25, 9)):
        ep = pad(ref, pin)
        count = sum(v.GetNetname() == '/GND' and ep.HitTest(v.GetPosition()) for v in vias)
        check(count >= wanted, f'{ref} exposed pad has at least {wanted} direct ground vias')
    faults = hole_errors(board)
    check(not faults, '; '.join(faults) or 'Holes: none under 0.3 mm, no more than 378, and none within 0.1 mm of '
          'a solder land (exposed pads excepted)')
    faults = bypass_errors(board)
    check(not faults, '; '.join(faults) or 'Every supply pin reaches its capacitors through 4 mm of copper or less, '
          'with a ground via beside each')
    # In1 is the unbroken ground reference; RF, crystal and USB stay on top.
    settings = json.loads(board_path.with_suffix('.kicad_pro').read_text())
    classes = {e['pattern']: e['netclass'] for e in settings['net_settings']['netclass_patterns']}
    tracks = [t for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    check(not any(t.GetLayer() == pcbnew.In1_Cu for t in tracks), 'No signal tracks on the In1 ground plane')
    faults = noise_errors(board, classes)
    check(not faults, '; '.join(faults) or 'No data line runs more than 2 mm within 0.6 mm of radio or crystal copper')
    top_only = {'RF_LOCAL', 'ANALOG_LOCAL', 'USB'}
    # Two short bottom hops: one joins the two D- contacts of the USB-C connector,
    # one brings the antenna line out from under the SMA (see antenna_errors).
    hops = {'/USB_DM_CONN', '/RF_SMA'}
    strays = [t.GetNetname() for t in tracks if classes.get(t.GetNetname()) in top_only
              and t.GetLayer() != pcbnew.F_Cu and (t.GetNetname() not in hops or t.GetLayer() != pcbnew.B_Cu)]
    strays += [v.GetNetname() for v in vias if classes.get(v.GetNetname()) in top_only
               and v.GetNetname() not in hops]
    check(not strays, 'RF, crystal and USB routes stay on the top layer, apart from two short hops')
    check(classes.get('/RF_SMA') == 'RF_LOCAL' and classes.get('/CC1101_XOSC_Q1') == 'ANALOG_LOCAL',
          'Net classes used by the layer check are present')
    # The simulated peaks in simulation/power_input.py also hold with 32 mm of track.
    damper = distance(pad('R79', 1), pad('U7', 1))
    measurements['R79.1_to_U7.1_mm'] = round(damper, 3)
    check(damper <= 20, 'Plug-in damper is within 20 mm of the load switch input')
    check(all(distance(pad('R79', 2), pad(ref, 1)) <= 5 for ref in ('C77', 'C78')),
          'Both damper capacitors are within 5 mm of R79')
    esd = distance(pad('D5', 1), pad('J2', 1))
    measurements['D5.1_to_J2.1_mm'] = round(esd, 3)
    check(esd <= 8, 'Antenna ESD clamp is within 8 mm of the SMA centre pin')
    legends = {d.GetText() for d in board.GetDrawings() if d.Type() == pcbnew.PCB_TEXT_T}
    check({'POWER: 5V WALL OR PC USB', 'I2C', 'RST', 'BOOT', 'USB-C', 'SMA'} <= legends,
          'Board legend states the power source, buttons and connectors')
    faults = header_label_errors(board)
    check(not faults, '; '.join(faults) or 'Every J3 pin carries its own name on both sides')
    # Boards arrive assembled: nothing may depend on a jumper or on USB
    # enumeration (CP2102N SUSPENDb never releases on a charger).
    check('J4' not in comps and not any('Jumper' in comp.findtext('footprint') for comp in comps.values()) and
          all(nets.get(('U5', pin), '').startswith('unconnected-') for pin in ('14', '15')),
          'No jumper to fit or solder; USB enumeration state does not gate the main rail')
    c76 = [math.hypot(xy(pad('C76', c))[0]-xy(pad('U6', u))[0], xy(pad('C76', c))[1]-xy(pad('U6', u))[1])
           for c, u in ((1, 3), (2, 4))]
    check(max(c76) <= 1.6 and not footprints['C76'].IsFlipped(),
          'C76 sits within 1.6 mm of both the buck VIN and GND pins')
    measurements['buck_bypass_pad_distances_mm'] = c76

    expected_footprints = {
        'U8':'Package_SO:VSSOP-8_2.3x2mm_P0.5mm',
        'U9':'Package_SO:SSOP-8_2.95x2.8mm_P0.65mm',
        'U10':'Package_TO_SOT_SMD:SOT-363_SC-70-6',
        'U11':'Package_TO_SOT_SMD:SOT-23-6',
        'Q1':'Package_TO_SOT_SMD:SOT-23', 'Q2':'Package_TO_SOT_SMD:SOT-23',
        'SW1':'Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2',
        'SW2':'Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2',
        'C10':'Capacitor_SMD:C_0402_1005Metric', 'D5':'Diode_SMD:D_SOD-882',
        'L1':'Inductor_SMD:L_Changjiang_FXL0420',
        'J5':'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal',
        'J3':'Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical',
        'C62':'Capacitor_SMD:C_0402_1005Metric',
        'J2':'Connector_Coaxial:SMA_BAT_Wireless_BWSMA-KWE-Z001',
        'U1':'ESP32_CC1101_RF:ESP32-WROOM-32E_NarrowBoard',
        'U2':'Package_DFN_QFN:Texas_RGP0020H_VQFN-20-1EP_4x4mm_P0.5mm_EP2.4x2.4mm',
    }
    for ref, expected in expected_footprints.items():
        check(comps[ref].findtext('footprint') == expected,
              ref+' uses the independently specified land pattern')

    mismatches = []
    for ref, comp in comps.items():
        if ref not in footprints:
            mismatches.append(f"{ref}: missing footprint")
            continue
        fp = footprints[ref]
        if fp.GetValue() != comp.findtext("value"):
            mismatches.append(f"{ref}: value mismatch")
        expected_id = comp.findtext('footprint')
        lib, leaf = expected_id.split(':', 1)
        actual_id = fp.GetFPID()
        # With a library name, DRC compares the land pattern with that library.
        if (str(actual_id.GetLibItemName()) != leaf or
                str(actual_id.GetLibNickname()) != ('' if ref in ADJUSTED else lib)):
            mismatches.append(f'{ref}: actual PCB footprint ID mismatch')
        pad_numbers = set()
        for p in fp.Pads():
            number = p.GetNumber()
            if number:
                pad_numbers.add(number)
            if number and nets.get((ref, number), "") != p.GetNetname():
                mismatches.append(f"{ref}.{number}: PCB/netlist net mismatch")
        for node in nets:
            if node[0] == ref and node[1] not in pad_numbers:
                mismatches.append(f'{ref}.{node[1]}: missing numbered PCB pad')
    allowed_mechanical = {**{f'MH{i}': 'MountingHole_2.7mm_M2.5' for i in range(1, 4)},
                          **{f'FID{i}': 'Fiducial_1mm_Mask2mm' for i in range(1, 7)}}
    check(sum(ref.startswith('FID') and not fp.IsFlipped() for ref, fp in footprints.items()) == 3 and
          sum(ref.startswith('FID') and fp.IsFlipped() for ref, fp in footprints.items()) == 3,
          'Three assembly fiducials on each side')
    for ref in set(footprints) - set(comps):
        fp = footprints[ref]
        if (ref not in allowed_mechanical or
                str(fp.GetFPID().GetLibItemName()) != allowed_mechanical[ref] or
                any(p.GetNumber() or p.GetNetname() for p in fp.Pads())):
            mismatches.append(ref+': unexpected PCB footprint')
    check(not mismatches, "All PCB references, actual footprint IDs, numbered pads, nets and values match XML")
    with args.bom.open() as source:
        rows = list(csv.DictReader(source))
    check(len(rows) == len(comps) and {r["Reference"] for r in rows} == set(comps),
          "BOM contains exactly every schematic footprint once")
    check(all(r["Value"] == comps[r["Reference"]].findtext("value") and
              r["Footprint"] == comps[r["Reference"]].findtext("footprint") for r in rows),
          "BOM values and footprints match schematic")
    bom_by_ref = {row['Reference']:row for row in rows}
    expected_parts = {
        'U5':'CP2102N-A02-GQFN24', 'U8':'TXU0202DCUR', 'U9':'SN74LVC2G125DCTR',
        'U10':'LM66100DCKR', 'U11':'TPS3808G33DBVR',
        'Q1':'MMBT3904-7-F', 'Q2':'MMBT3904-7-F', 'Y1':'ABM8-26.000MHZ-10-D-1-G-T',
        'SW1':'KMR221NGLFS', 'SW2':'KMR221NGLFS',
        'C40':'GRM1555C1H101JA01D', 'C41':'GRM1555C1H101JA01D', 'C62':'GRM1555C1H101JA01D',
        'C10':'GRM155R71C104KA88D', 'C72':'GRM155R71C104KA88D',
        'C73':'GRM155R71C104KA88D', 'C74':'GRM155R71C104KA88D', 'C75':'CC0603KRX7R7BB105',
        'C76':'GRM155R71C104KA88D', 'R78':'RC0402JR-070RL',
        'C77':'CC1206MKX5R8BB226', 'C78':'CC1206MKX5R8BB226', 'R79':'RL0805FR-070R47L', 'L1':'FXL0420-4R7-M',
        'L40':'LQW15AN2N2C10D', 'L41':'LQW15AN10NG00D', 'L52':'LQW15AN10NG00D', 'L45':'LQW15AN5N6B80D',
        'L46':'LQW15AN3N6B80D', 'L43':'LQW15AN22NG00D', 'L48':'LQW15AN22NG00D', 'L51':'LQW15AN22NG00D',
        'R14':'RC0603FR-071KL', 'C15':'CC0402KRX7R9BB103', 'R82':'RC0603FR-07330RL',
        'R83':'RC0402FR-0749R9L', 'R84':'RC0402FR-0749R9L',
        'D3':'19-217/GHC-YR1S2/6T', 'D4':'19-217/GHC-YR1S2/6T', 'R62':'RC0402FR-07100KL', 'D5':'PESD5V0F1BL,315',
        'R80':'RC0402FR-074K7L', 'R81':'RC0402FR-074K7L',
        'J2':'BWSMA-KWE-Z001', 'J3':'PZ254V-11-10P', 'J5':'SM04B-SRSS-TB(LF)(SN)', 'F1':'MF-NSMF075-2',
        'R36':'RC0603FR-0710KL', 'R72':'RC0603FR-0710KL', 'R73':'RC0603FR-0710KL',
        'R11':'RC0603FR-071KL', 'R74':'RC0603FR-071KL',
        'R76':'RC0603FR-07100KL', 'R77':'RC0603FR-07100KL',
    }
    for ref, expected in expected_parts.items():
        row = bom_by_ref.get(ref, {})
        check(row.get('Proposed part') == expected and row.get('Qty per board') == '1' and row.get('DNP') == 'no',
              ref+' populated BOM part is '+expected)
    check(all(row['Proposed part'].strip() for row in rows if int(row['Qty per board']) > 0),
          'Every populated BOM position has an exact purchasing number')
    faults = order_errors(csv_rows(HERE / 'sourcing-jlcpcb.csv'), csv_rows(HERE / 'jlcpcb-catalog.csv'),
                          placements(board))
    check(not faults, '; '.join(faults) or
          'Order list: every number is the intended part and every angle fits the assembler drawing')
    faults = band_errors((HERE.parent / 'docs/design.md').read_text(), nets)
    check(not faults, '; '.join(faults) or 'Band table in docs/design.md selects the right path in both switches')
    def shown(path):  # Reports are publishable: no home-directory paths.
        path = path.resolve()
        return str(path.relative_to(HERE.parent)) if HERE.parent in path.parents else path.name
    report = {"status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
              "revision": metadata['revision'], "board": shown(board_path),
              "netlist": shown(args.netlist), "bom": shown(args.bom),
              "scope": "Pin, BOM and geometry checks on the design files, not bench validation.",
              "checks": checks, "measurements": measurements,
              "parity_mismatches": mismatches, "footprints": len(footprints)}
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['status']}: {sum(c['pass'] for c in checks)}/{len(checks)} checks")
    for c in checks:
        if not c["pass"]:
            print("FAIL:", c["check"])
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
