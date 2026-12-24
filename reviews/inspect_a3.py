"""Run with KiCad 10's pcbnew Python on one A3 checkout. Read-only.

    <kicad-python> inspect_a3.py REPO /path/to/kicad-cli > report.json

Only population mismatches set exit 2. Geometry is evidence for review.
Never produces an order file. The repository must be trusted to run route_metrics.
"""
import argparse
import collections
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew as p

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('repo', type=Path)
parser.add_argument('cli')
args = parser.parse_args()
hw = args.repo.resolve() / 'hardware'
sys.path.insert(0, str(hw))
from route_metrics import Network

pcb = hw / 'A3-routing-candidate.kicad_pcb'
sch = hw / 'esp32-cc1101-multiband.kicad_sch'
bom = hw / 'bom-draft.csv'
board = p.LoadBoard(str(pcb))
fps = {f.GetReference(): f for f in board.GetFootprints()}


def load(path, key):
    with path.open(newline='') as source:
        rows = list(csv.DictReader(source))
    result = {r[key]: r for r in rows}
    if not rows or len(result) != len(rows):
        raise ValueError(f'Empty file or duplicate references in {path.name}')
    return result


def pos(v):
    return [round(v.x / 1e6, 6), round(v.y / 1e6, 6)]


def export(mode, fmt, source, target, *flags):
    subprocess.run([args.cli, mode, 'export', fmt, '--exclude-dnp', *flags,
                    '-o', str(target), str(source)], check=True, stdout=subprocess.DEVNULL)


with tempfile.TemporaryDirectory() as work:
    parts = Path(work) / 'symbols.csv'
    placement = Path(work) / 'placements.csv'
    export('sch', 'bom', sch, parts)
    export('pcb', 'pos', pcb, placement, '--units', 'mm', '--format', 'csv')
    symbols, positions = load(parts, 'Refs'), load(placement, 'Ref')
rows = load(bom, 'Reference')
installed = {r for r, row in rows.items() if int(row['Qty per board'])}
dnps = {r for r, row in rows.items() if row['DNP'] == 'yes'}
errors = {}
for name, observed in [('schematic_BOM', set(symbols)), ('PCB_pos', set(positions))]:
    errors[name + '_extra'] = sorted(observed - installed)
    errors[name + '_missing'] = sorted(installed - observed)
errors['PCB_DNP_difference'] = sorted(dnps ^ {r for r, f in fps.items() if f.IsDNP()})
errors['value_footprint_or_quantity'] = []
for r in sorted(installed & set(positions) & set(symbols)):
    a, b, c = rows[r], positions[r], symbols[r]
    if (not a['Proposed part'].strip() or a['Value'] != b['Val'] or a['Value'] != c['Value']
            or a['Footprint'] != c['Footprint'] or a['Footprint'].split(':')[-1] != b['Package']
            or (int(a['Qty per board']), int(a['Qty for five']), int(c['Qty'])) != (1, 5, 1)
            or r in dnps):
        errors['value_footprint_or_quantity'].append(r)
errors['zero_quantity_needs_review'] = sorted(r for r in rows.keys() - installed
                                             if r not in dnps and not r.startswith('TP'))

# Check drill edges against the F.Cu polygon, including circular drill radius.
# Test footprint thermal holes separately from free routing vias.
vias = [t for t in board.GetTracks() if isinstance(t, p.PCB_VIA)]
near, thermal = [], {}
for r, f in sorted(fps.items()):
    pads = list(f.Pads())
    for q in pads:
        if q.GetAttribute() != p.PAD_ATTRIB_SMD or not q.GetNumber() or not q.IsOnLayer(p.F_Cu):
            continue
        copper = q.GetEffectivePolygon(p.F_Cu)
        for v in vias:
            loc = v.GetPosition()
            distance = copper.Distance(loc)
            gap = round((distance - v.GetDrillValue() / 2) / 1e6, 6)
            if gap <= 0.125:
                near.append(dict(pad=r+'.'+q.GetNumber(), xy_mm=pos(loc),
                                 drill_mm=v.GetDrillValue()/1e6, center_in_pad=bool(q.HitTest(loc)),
                                 edge_intersects=gap < 0, gap_mm=max(gap, 0),
                                 outside_center_overlap_mm=-gap if distance > 0 and gap < 0 else None))
    if r not in ('U1','U2'):
        continue
    holes = [q for q in pads if q.GetDrillSize().x]
    # For U1/U2, the nominal paste shapes have zero local paste adjustments.
    windows = [q.GetEffectivePolygon(p.F_Cu) for q in pads if q.IsOnLayer(p.F_Paste)]
    thermal[r] = {'hole_count': len(holes),
                  'drill_diameters_mm': sorted(set(q.GetDrillSize().x/1e6 for q in holes)),
                  'hole_centers_in_nominal_paste_mm': [pos(q.GetPosition()) for q in holes
                            if min(w.Distance(q.GetPosition()) for w in windows) == 0]}

supply = Network(board, '/+3V3_RF')
paths = {}
for start, end in [('U2.9','C22.1'), ('U2.14','U2.15')]:
    _, edges = supply.path(start, end)
    paths[start+' to '+end] = {
        'trace_mm': round(sum(e.get('length_mm',0) for e in edges), 4),
        'vias': sum(e['kind']=='via' for e in edges), 'model_edges': edges}
j4 = {q.GetNumber(): {'net':q.GetNetname(), 'xy_mm':pos(q.GetPosition())}
      for q in fps['J4'].Pads()}
# RF branches are verified as actual pad-to-pad nets, independent of switch logic.
branches = {
    'common input': ['B1.1','L40.1','L40.2','L41.1','L41.2','U3.22'],
    '315': ['U3.14','L42.1','L42.2','L43.1','L43.2','L44.1','L44.2','U4.8'],
    '433': ['U3.11','L46.1','L46.2','L47.1','L47.2','L48.1','L48.2','L49.1','L49.2','U4.11'],
    '868 and 915': ['U3.8','L50.1','L50.2','L51.1','L51.2','U4.14'],
    'common output': ['U4.22','L52.1','L52.2','R41.1','R41.2','J2.1']}
nets = {r+'.'+q.GetNumber(): q.GetNetname() for r, f in fps.items() for q in f.Pads()}
for name, path in branches.items():
    for a,b in zip(path[::2],path[1::2]):
        if not nets[a] or nets[a]!=nets[b] or any(x.split('.')[0] not in installed for x in [a,b]):
            raise ValueError('Check RF link '+a+' to '+b)

report = dict(
    scope='A3 review only. Pin nets and nominal geometry cannot establish performance or assembly yield.',
    inputs={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [pcb,pcb.with_suffix('.kicad_pro'),sch,bom]},
    population=dict(csv_lines=len(rows), distinct_proposals=len({rows[r]['Proposed part'] for r in installed}),
                    installed=len(installed),dnp=sorted(dnps),pcb_placements=len(positions),
                    pcb_sides=dict(collections.Counter(t['Side'] for t in positions.values())),
                    schematic_bill_excluding_dnp=len(symbols), differences=errors),
    vias=len(vias), drill_screen='Free via edge to numbered top SMD copper within 0.125 mm. Review distance only, no process tolerances. Gap clipped at zero.',
    near_drills=near, footprint_thermal_holes=thermal, J4_top_left_origin_y_down=j4,
    supply_model='Repo least-resistance trace model excludes via barrels from length, pad spreading and return path. No RF simulation.',
    supply=paths, RF_series_pad_pairs=branches)
print(json.dumps(report, indent=2))
sys.exit(2 if any(errors.values()) else 0)
