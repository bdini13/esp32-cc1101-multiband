#!/usr/bin/env python3
"""5 V input and power-path model for this board.

    python3 simulation/power_input.py [--json FILE]

Three questions, answered with simple circuit integration and datasheet values:

1. Plug-in: does cable inductance ring the ceramic input capacitors past the
   absolute maximum of the CP2102N (U5, 5.8 V: data sheet revision 1.5, table
   3.10), or of the TPS22918 (U7) and LM66100 (U10), 6 V?
2. Start-up: how much current does the slew-limited main rail draw?
3. Running: buck temperature and lowest usable adapter voltage at full load.

Simulation only. Cable, fuse and capacitor values are typical ranges, not
measurements of a particular adapter or board.
"""
import argparse
import json
from pathlib import Path

LIMITS_V = {'u5': 5.8, 'u7': 6.0}
SUPPLIES_V = 5.25, 5.5                         # upper limits of USB 2.0 and of USB-C
AT_SWITCH = [(1e-6, .15)]                      # C75: value, loss at 5 V. D2, U7, the fuse and the damper are here
AT_USB_CHIP = [(4.7e-6, .45), (.1e-6, .10)]    # C9, C7
TRACE = (.040, 5.8e-9)                         # 18 mm of track between the two, ohms and henries
DAMPER = (44e-6, .30, .47 + .02)               # C77 and C78 together, their loss at 5 V, R79 and its copper
CLAMP = (6.8, .35)                             # D2 breakdown and dynamic resistance
CABLES = {                                     # henries, cable ohms, fuse ohms
    'short stiff cable': (.35e-6, .08, .10), 'typical 1 m': (.70e-6, .15, .15),
    'thin 2 m': (1.40e-6, .35, .15), 'low-loss worst case': (1.00e-6, .10, .09)}
EXTREME = (3.00e-6, .11, .09), .8              # long and unusually thick; every capacitor 20 % low


def biased(c, loss, v):
    return c*max(.25, 1 - loss*(max(v, 0)/5)**1.3)


def plug_in(cable, damper=DAMPER, supply=SUPPLIES_V[0], trace=TRACE, scale=1., dt=2e-9, end=60e-6):
    """Peak voltage at the load switch (U7) and at the USB chip (U5) after a hot plug."""
    ind, r_cable, r_fuse = cable
    sw = usb = vd = i = it = peak_sw = peak_usb = 0.
    for _ in range(int(end/dt)):
        i_damp = (sw - vd)/damper[2] if damper else 0.
        if damper:
            vd += i_damp/scale/biased(damper[0], damper[1], vd)*dt
        i += (supply - i*(r_cable + r_fuse) - sw)/ind*dt
        it += (sw - usb - it*trace[0])/trace[1]*dt
        clamp = max(0., (sw - CLAMP[0])/CLAMP[1])
        sw += (i - clamp - it - i_damp)/scale/sum(biased(c, k, sw) for c, k in AT_SWITCH)*dt
        usb += it/scale/sum(biased(c, k, usb) for c, k in AT_USB_CHIP)*dt
        peak_sw, peak_usb = max(peak_sw, sw), max(peak_usb, usb)
    return peak_sw, peak_usb


def start_up(ct_pf=10000., bulk=22e-6 + .1e-6):
    """TPS22918 slew: t(10-90 %) in us/V is about 0.55*CT(pF)+30 at 5 V."""
    t_rise = (.55*ct_pf + 30)*5*1e-6
    return {'rise_ms': round(t_rise*1e3, 1), 'inrush_ma': round(bulk*.8*5/t_rise*1e3, 1)}


def running(load_a, v_adapter=5.0, efficiency=.88, r_path=.65, theta_ja=89., ambient=40.):
    """r_path covers cable, fuse, U7, U10 and copper; theta is AP63203 TSOT26."""
    p_out = 3.3*load_a
    v_in = v_adapter
    for _ in range(60):
        v_in = v_adapter - r_path*p_out/efficiency/v_in
    loss = p_out*(1/efficiency - 1)
    inductor = load_a**2*.105
    return {'load_a': load_a, 'buck_input_v': round(v_in, 2), 'input_a': round(p_out/efficiency/v_in, 3),
            'buck_junction_c': round(ambient + (loss - inductor)*theta_ja)}


def minimum_adapter(load_a, v_min=3.8):
    v = 6.
    while v > 3.8 and running(load_a, v)['buck_input_v'] >= v_min + .01:
        v -= .01
    return round(v, 2)


def peaks(*args, **options):
    u7, u5 = plug_in(*args, **options)
    return {'u5': round(u5, 2), 'u7': round(u7, 2)}


def report():
    return {
        'kind': 'SIMULATION_NOT_MEASUREMENT', 'absolute_maximum_v': LIMITS_V,
        'plug_in_peak_v': {f'{supply} V supply': {
            **{name: {'without_damper': peaks(cable, None, supply), 'with_damper': peaks(cable, supply=supply)}
               for name, cable in CABLES.items()},
            'extreme corner': {'with_damper': peaks(EXTREME[0], supply=supply, scale=EXTREME[1])}}
            for supply in SUPPLIES_V},
        'start_up': start_up(),
        'running_at_40c_ambient': [running(a) for a in (.15, .35, .56)],
        'lowest_adapter_v_at_0.56a': minimum_adapter(.56)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--json', type=Path)
    args = ap.parse_args()
    r = report()
    print(json.dumps(r, indent=2))
    if args.json:
        args.json.write_text(json.dumps(r, indent=2) + '\n')


if __name__ == '__main__':
    main()
