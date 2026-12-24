#!/usr/bin/env python3
"""Second-opinion check of the routed A3 board WITHOUT KiCad. Read-only.

Uses its own .kicad_pcb/.kicad_sch parser and polygon geometry, so it does not
share code or libraries with hardware/audit_*.py or tools/preflight.py.

    python3 -m pip install sexpdata shapely
    python3 reviews/claude/check_board.py > tmp/claude-board.json

Exit 0 = no shorts, opens or net mismatches. Findings are data, not approvals.
Zone fills are read as saved in the file; this does not refill them.
"""
import collections
import csv
import hashlib
import heapq
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import sexpdata
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree

HW = Path(__file__).resolve().parents[2] / 'hardware'
CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu']


def raw(x):
    return x.value() if isinstance(x, sexpdata.Symbol) else x


def kids(e, key):
    return [c for c in e if isinstance(c, list) and c and raw(c[0]) == key]


def val(e, key):
    found = kids(e, key)
    return raw(found[0][1]) if found else None


def net_of(e):
    found = kids(e, 'net')
    return str(raw(found[0][-1])) if found else ''


def shape(p, w, h):
    kind = raw(p[3])
    if kind in ('circle', 'oval'):
        r, dx, dy = min(w, h) / 2, max(w - h, 0) / 2, max(h - w, 0) / 2
        return LineString([(-dx, -dy), (dx, dy)]).buffer(r, 32) if dx or dy else Point(0, 0).buffer(r, 32)
    if kind == 'roundrect':
        r = val(p, 'roundrect_rratio') * min(w, h)
        return box(-w/2 + r, -h/2 + r, w/2 - r, h/2 - r).buffer(r, 16)
    return box(-w/2, -h/2, w/2, h/2)


def load(path):
    tree = sexpdata.loads(path.read_text())
    pads, tracks, vias, zones, dnp = [], [], [], [], set()
    for f in kids(tree, 'footprint'):
        at = kids(f, 'at')[0]
        turn = math.radians(-(at[3] if len(at) > 3 else 0))
        ref = next(p[2] for p in kids(f, 'property') if p[1] == 'Reference')
        if any(raw(a) == 'dnp' for a in (kids(f, 'attr') or [[]])[0]):
            dnp.add(ref)
        for p in kids(f, 'pad'):
            o = kids(p, 'at')[0]
            x = at[1] + o[1]*math.cos(turn) - o[2]*math.sin(turn)
            y = at[2] + o[1]*math.sin(turn) + o[2]*math.cos(turn)
            _, w, h = kids(p, 'size')[0]
            geom = rotate(shape(p, w, h), -(o[3] if len(o) > 3 else 0), origin=(0, 0))
            layers = [raw(l) for l in kids(p, 'layers')[0][1:]]
            pads.append(dict(ref=ref, num=str(raw(p[1])), kind=raw(p[2]), x=x, y=y, w=w,
                             geom=translate(geom, x, y), net=net_of(p), drill=bool(kids(p, 'drill')),
                             cu=[l for l in CU if l in layers or '*.Cu' in layers]))
    for t in kids(tree, 'segment'):
        a, b = kids(t, 'start')[0][1:3], kids(t, 'end')[0][1:3]
        tracks.append(dict(a=tuple(a), b=tuple(b), w=val(t, 'width'), layer=val(t, 'layer'), net=net_of(t)))
    for v in kids(tree, 'via'):
        _, x, y = kids(v, 'at')[0][:3]
        vias.append(dict(x=x, y=y, size=val(v, 'size'), drill=val(v, 'drill'), net=net_of(v)))
    for z in kids(tree, 'zone'):
        name = val(z, 'net_name') or net_of(z)
        for f in kids(z, 'filled_polygon'):
            pts = [(q[1], q[2]) for q in kids(f, 'pts')[0][1:]]
            zones.append(dict(net=str(name), layer=val(f, 'layer'), geom=Polygon(pts).buffer(0)))
    if kids(tree, 'arc'):
        raise SystemExit('Track arcs are not supported by this checker')
    return pads, tracks, vias, zones, dnp


def stroke(t):
    return (LineString([t['a'], t['b']]) if t['a'] != t['b'] else Point(t['a'])).buffer(t['w']/2)


def copper_check(pads, tracks, vias, zones):
    """Union-find over touching same-net copper; min spacing between other nets."""
    items, parent = [], []

    def add(net, layers, geom, label):
        parent.append(len(parent))
        items.extend((net, l, geom, label, len(parent) - 1) for l in layers)

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for p in pads:
        if p['kind'] != 'np_thru_hole' and p['cu']:
            add(p['net'], p['cu'], p['geom'], f"{p['ref']}.{p['num']}")
    for t in tracks:
        add(t['net'], [t['layer']], stroke(t), 'track')
    for v in vias:
        add(v['net'], CU, Point(v['x'], v['y']).buffer(v['size']/2, 32), 'via')
    for z in zones:
        add(z['net'], [z['layer']], z['geom'], 'zone')
    shorts, spacing = [], {}
    for layer in CU:
        here = [i for i in items if i[1] == layer]
        tree = STRtree([i[2] for i in here])
        for k, a in enumerate(here):
            for j in tree.query(a[2].buffer(.3)):
                if j <= k:
                    continue
                b, d = here[j], a[2].distance(here[j][2])
                if a[0] == b[0]:
                    if d <= 1e-4:
                        parent[root(a[4])] = root(b[4])
                elif d < 1e-6:
                    shorts.append([layer, a[0], a[3], b[0], b[3]])
                elif d < spacing.get(layer, (9,))[0]:
                    spacing[layer] = (round(d, 4), a[0], b[0])
    groups = collections.defaultdict(set)
    for net, _, _, label, i in items:
        if '.' in label and net:
            groups[net].add(root(i))
    return shorts, sorted(n for n, g in groups.items() if len(g) > 1), spacing


def supply_path(pads, tracks, vias, net, start, end):
    """Shortest routed track length (mm) and layer changes between two pads."""
    graph, key = collections.defaultdict(list), lambda p, l: (round(p[0], 3), round(p[1], 3), l)
    for t in tracks:
        if t['net'] == net:
            a, b, d = key(t['a'], t['layer']), key(t['b'], t['layer']), math.dist(t['a'], t['b'])
            graph[a].append((b, d, 0)); graph[b].append((a, d, 0))
    for v in vias:
        if v['net'] == net:
            for m in CU:
                for n in CU:
                    if m != n:
                        graph[key((v['x'], v['y']), m)].append((key((v['x'], v['y']), n), 0, 1))
    touch = {}
    for p in pads:
        if p['net'] == net:
            on = [n for n in graph if n[2] == 'F.Cu' and p['geom'].buffer(.01).contains(Point(n[:2]))]
            touch[f"{p['ref']}.{p['num']}"] = on
            for m in on:
                graph[m] += [(n, 0, 0) for n in on if n != m]
    queue, seen = [(0, 0, n) for n in touch[start]], set()
    while queue:
        d, changes, n = heapq.heappop(queue)
        if n in seen:
            continue
        seen.add(n)
        if n in touch[end]:
            return dict(track_mm=round(d, 3), layer_changes=changes)
        for m, w, c in graph[n]:
            heapq.heappush(queue, (d + w, changes + c, m))
    return None


def main():
    pcb, sch = HW / 'A3-routing-candidate.kicad_pcb', HW / 'esp32-cc1101-multiband.kicad_sch'
    pads, tracks, vias, zones, dnp = load(pcb)
    wanted = {(n.get('ref'), n.get('pin')): net.get('name')
              for net in ET.parse(HW / 'esp32-cc1101-multiband.xml').getroot().iter('net') for n in net.iter('node')}
    mismatch = [f"{p['ref']}.{p['num']}" for p in pads
                if p['num'] and p['net'] != (wanted.get((p['ref'], p['num'])) or '')]
    shorts, opens, spacing = copper_check(pads, tracks, vias, zones)
    # CL-02 / CL-08: free via drill edge against numbered top SMD copper
    drills = [dict(pad=f"{p['ref']}.{p['num']}", via=[v['x'], v['y']], drill=v['drill'],
                   gap_mm=round(p['geom'].distance(Point(v['x'], v['y'])) - v['drill']/2, 3))
              for v in vias for p in pads
              if p['kind'] == 'smd' and p['num'] and 'F.Cu' in p['cu']
              and p['geom'].distance(Point(v['x'], v['y'])) - v['drill']/2 < .125]
    # CL-06: ground holes in each QFN exposed pad, and nearest ones outside it
    grounding = {}
    for ref, num in (('U2', '21'), ('U3', '25'), ('U4', '25'), ('U5', '25')):
        ep = max((p for p in pads if (p['ref'], p['num']) == (ref, num)), key=lambda p: p['w'])['geom']
        gaps = [ep.distance(Point(v['x'], v['y'])) for v in vias if v['net'] == '/GND']
        grounding[ref] = dict(holes_in_pad=sum(g == 0 for g in gaps) + sum(
                                  p['ref'] == ref and p['num'] == num and p['drill'] for p in pads),
                              nearest_outside_mm=[round(g, 2) for g in sorted(gaps) if 0 < g < 2])
    # CL-03: symbols a native BOM export would include
    symbols = {}
    for e in kids(sexpdata.loads(sch.read_text()), 'symbol'):
        ref = next(p[2] for p in kids(e, 'property') if p[1] == 'Reference')
        symbols[ref] = val(e, 'in_bom') == 'yes' and val(e, 'dnp') != 'yes'
    with (HW / 'bom-draft.csv').open(newline='') as source:
        fitted = {r['Reference'] for r in csv.DictReader(source) if int(r['Qty per board'])}
    exported = {r for r, keep in symbols.items() if keep}
    c1, u6 = ({(p['ref'], p['num']): p for p in pads}[k] for k in (('C1', '2'), ('U6', '4')))
    report = dict(
        pcb_sha256=hashlib.sha256(pcb.read_bytes()).hexdigest(),
        sch_sha256=hashlib.sha256(sch.read_bytes()).hexdigest(),
        pads=len(pads), tracks=len(tracks), vias=len(vias),
        pad_net_mismatches=mismatch, shorts=shorts, open_nets=opens, min_spacing_mm=spacing,
        drill_edge_to_smd_pad=drills, qfn_exposed_pad_grounding=grounding,
        schematic_bom=dict(would_export=len(exported), intended=len(fitted), extra=sorted(exported - fitted),
                           missing=sorted(fitted - exported)),
        c1_ground_to_u6_ground_mm=round(math.dist((c1['x'], c1['y']), (u6['x'], u6['y'])), 2),
        radio_supply_paths={f'{a}-{b}': supply_path(pads, tracks, vias, '/+3V3_RF', a, b) for a, b in (
            ('U2.4', 'C21.1'), ('U2.9', 'C22.1'), ('U2.11', 'C23.1'), ('U2.14', 'C24.1'),
            ('U2.15', 'C25.1'), ('U2.18', 'C26.1'))},
        rf_net_length_mm={n: round(sum(math.dist(t['a'], t['b']) for t in tracks if t['net'] == n), 2)
                          for n in ('/RF_315_OUT', '/RF868_B', '/RF_COMBINED', '/RF_SMA')},
        fiducials=sum(p['ref'].startswith('FID') for p in pads))
    print(json.dumps(report, indent=1))
    return 1 if mismatch or shorts or opens else 0


if __name__ == '__main__':
    sys.exit(main())
