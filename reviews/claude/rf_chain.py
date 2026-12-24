#!/usr/bin/env python3
"""First-order model of the A3 receive path, antenna to CC1101. No dependencies.

    python3 reviews/claude/rf_chain.py

It answers one question: do the borrowed starting values look usable on all four
bands before anyone pays for lab time? Target loads are TI's published optimum
differential impedances (CC1101 datasheet, RF receive/transmit sections).
Assumes an ideal 50:100 ohm balun, inductor Q of 45, 0.09 pF per 0402 pad and
rough trace lengths. Balun imbalance, coupling and the real chip impedance are
NOT modelled. Trust the ranking of the bands more than the decibels.
"""
import math
import random

BANDS = {315.0: ('315', 122+31j), 433.92: ('433', 116+41j),
         868.35: ('868/915', 86.5+43j), 915.0: ('868/915', 86.5+43j)}
FITTED = dict(L52=2.2, L44=10, L45=3.6, C45=8, L42=10, C49=6.2, L48=15, C47=10,
              L51=10, C50=0, C44=1.2, L41=6.8, L40=3.3, C42=.6)
SWITCH_DB = {315.0: .85, 433.92: .85, 868.35: .90, 915.0: .90}  # typical, each of two PE42442
BALUN_DB = 1.0  # datasheet maximum


def mismatch_db(mhz, parts, z0=50, pad_pf=.09, q=45, eps=3.3):
    w, z = 2e6*math.pi*mhz, complex(50)
    branch, target = BANDS[mhz]

    def ind(nh):
        return complex(w*nh*1e-9/q, w*nh*1e-9)

    def cap(pf):
        return complex(0, -1/(w*pf*1e-12))

    def shunt(z, other):
        return 1/(1/z + 1/other)

    def line(z, mm, pads):
        t = math.tan(w*math.sqrt(eps)/3e8*mm*1e-3)
        z = z0*(z + 1j*z0*t)/(z0 + 1j*z*t)
        return shunt(z, cap(pad_pf*pads))
    z = line(z, 7, 3) + ind(parts['L52'])
    z = line(z, 8, 2)                                    # through U4
    if branch == '315':
        z = line(z, 9, 2) + ind(parts['L44'])
        z = shunt(line(z, 0, 3), ind(parts['L45']) + cap(parts['C45'])) + ind(parts['L42'])
        z = line(z, 4, 1)
    elif branch == '433':
        z = shunt(line(z, 4, 3), cap(parts['C49'])) + ind(parts['L48'])
        z = shunt(line(z, 0, 3), cap(parts['C47']))
        z = line(z, 2, 1)
    else:
        z = line(z, 9, 2) + ind(parts['L51'])
        z = line(z, 6, 3)
        if parts['C50']:
            z = shunt(z, cap(parts['C50']))
    z = shunt(line(z, 0, 1), cap(parts['C44'])) + ind(parts['L41'])   # through U3
    z = line(line(z, 0, 2) + ind(parts['L40']), 1, 1)
    diff = shunt(2*z + 2*cap(100), cap(parts['C42']))
    gamma = (diff - target)/(diff + target.conjugate())
    return -10*math.log10(1 - abs(gamma)**2)


def main():
    random.seed(1)
    print('Mismatch with fitted values, dB; range is 5th-95th percentile over')
    print('parts +/-7 %, pads 0.05-0.20 pF, Q 25-70. Total adds switches and balun.')
    for f in BANDS:
        runs = sorted(mismatch_db(f, {k: v*random.uniform(.93, 1.07) for k, v in FITTED.items()},
                                  pad_pf=random.uniform(.05, .2), q=random.uniform(25, 70)) for _ in range(4000))
        m = mismatch_db(f, FITTED)
        print(f'  {f:7.2f} MHz  {m:4.2f}  ({runs[200]:.2f}-{runs[3800]:.2f})  total about {m + 2*SWITCH_DB[f] + BALUN_DB:.1f}')
    print('Trace impedance 40 / 50 / 60 ohm instead of controlled 50, mismatch dB')
    for f in BANDS:
        print(f'  {f:7.2f} MHz ', *(f'{mismatch_db(f, FITTED, z0=z):.2f}' for z in (40, 50, 60)))
    print('Upper-band tuning candidates, mismatch dB at 868.35 / 915 MHz')
    for change in (dict(L51=10), dict(L51=6.8), dict(L51=3.3), dict(L51=2.2), dict(C50=1.5), dict(C50=2.7)):
        p = {**FITTED, **change}
        print('  ', change, *(f'{mismatch_db(f, p):.2f}' for f in (868.35, 915.0)))
    print('433 MHz tuning candidates, mismatch dB')
    for c in (10, 8.2, 6.8, 5.6):
        print(f'   C47={c} pF {mismatch_db(433.92, {**FITTED, "C47": c}):.2f}')


if __name__ == '__main__':
    main()
