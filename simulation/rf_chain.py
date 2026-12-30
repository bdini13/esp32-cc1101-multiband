#!/usr/bin/env python3
"""RF path model, antenna connector to CC1101, using this board's geometry.

    python3 simulation/rf_chain.py [--json FILE]

A linear ladder model: real trace lengths and widths read from the routed
board, their loss on this stackup, 0402 pad capacitance, finite inductor Q and
capacitor ESR/ESL, and the PE42442 switches as a loss resistance with stray
capacitance. It answers two questions before any money is spent: do the fitted
matching values land close to what the CC1101 wants in each band, and does that
survive the things that are not known yet (switch and pad strays, part tolerance,
balun phase)?

It is a simulation, not a measurement. The balun is treated as an ideal
50:100 ohm transformer with a datasheet loss and an unknown electrical length.
Layout coupling is not modelled. Trust comparisons more than absolute decibels.
"""
import argparse
import cmath
import json
import math
import random
from pathlib import Path

# CC1101 datasheet: optimum differential load seen from the RF_P/RF_N pins.
BANDS = {315.0: ('315', 122 + 31j), 433.92: ('433', 116 + 41j),
         868.35: ('868', 86.5 + 43j), 915.0: ('868', 86.5 + 43j)}
BALUN_LOSS_DB = 1.0   # datasheet maximum
EPS_EFF = 3.3         # 0.35 mm microstrip on 0.21 mm of FR-4
LINE = {'wide': 51.0, 'thin': 63.0}   # 0.35 mm and 0.20 mm traces, ohms
TRACE_LOSS = .76, .00575              # copper and FR-4, dB per metre: fixed part, and per MHz

# Values in nH and pF; 0 = 0 ohm link or not fitted. BORROWED is the published
# M5Stack Cap CC1101, kept for comparison. FITTED is what this board carries, on
# the same positions: chosen here for its longer traces, to lose little and to
# hold back harmonics. audit_design.py compares FITTED with the schematic.
BORROWED = dict(C42=.6, L40=3.3, C43=0, L41=6.8, C44=1.2, L42=10, L45=3.6, C45=8, L43=0, C46=0, L44=10,
                L46=0, C47=10, L47=0, C48=0, L48=15, C49=6.2, L49=0,
                L50=0, C50=0, L51=10, C51=0, C52=0, L52=2.2, C53=0)
FITTED = dict(C42=0, L40=2.2, C43=0, L41=10, C44=1.2, L42=0, L45=5.6, C45=8, L43=22, C46=10, L44=0,
              L46=3.6, C47=1.2, L47=0, C48=8, L48=22, C49=8, L49=0,
              L50=0, C50=0, L51=22, C51=0, C52=0, L52=10, C53=0)
NOMINAL = dict(pad=.095, q=45., esr=.25, esl=.35, sw_r=9., sw_c=.25, tvs=.4, sma=.8, via=.7,
               balun_deg=30.)


class Ladder:
    """Impedance looking from the CC1101 side back to the antenna, plus loss."""

    def __init__(self, mhz, parts, env, z=50.):
        self.w, self.p, self.e, self.z, self.gain = 2e6*math.pi*mhz, parts, env, complex(z), 1.

    def series(self, zs):
        out = self.z + zs
        self.gain *= self.z.real/out.real if out.real else 0
        self.z = out

    def shunt(self, zp):
        y, yp = 1/self.z, 1/zp
        self.gain *= y.real/(y + yp).real
        self.z = 1/(y + yp)

    def line(self, mm, kind='wide'):
        z0, m = LINE[kind], mm*1e-3
        a = (TRACE_LOSS[0] + TRACE_LOSS[1]*self.w/(2e6*math.pi))*m/8.686      # nepers
        g, t = abs((self.z - z0)/(self.z + z0))**2, cmath.tanh(complex(a, self.w*math.sqrt(EPS_EFF)/3e8*m))
        self.gain *= math.exp(-2*a)*(1 - g)/(1 - g*math.exp(-4*a))
        self.z = z0*(self.z + z0*t)/(z0 + self.z*t)

    def stray(self, pf):
        if pf > 0:
            self.shunt(complex(0, -1/(self.w*pf*1e-12)))

    def pads(self, n):
        self.stray(self.e['pad']*n)

    def ind(self, ref):
        nh = self.p[ref]
        x = self.w*nh*1e-9
        self.series(complex(x/self.e['q'], x) if nh else complex(.03, self.w*.4e-9))

    def zcap(self, pf):
        return complex(self.e['esr'], self.w*self.e['esl']*1e-9 - 1/(self.w*pf*1e-12))

    def cap(self, ref, stub=1.2):
        """Shunt capacitor on a short stub; an empty land is only its pad."""
        if self.p[ref]:
            self.shunt(self.zcap(self.p[ref]) + 1j*self.w*stub*.3e-9)
        self.pads(1)

    def switch(self):
        self.stray(self.e['sw_c'])
        self.series(complex(self.e['sw_r'], self.w*.4e-9))
        self.stray(self.e['sw_c'])


def chain(mhz, parts, env, path=None):
    """Return (impedance at the balun 50 ohm pin, power gain antenna->balun)."""
    n = Ladder(mhz, parts, env)
    path = path or BANDS[mhz][0]
    n.stray(env['sma']); n.line(3.9)                     # SMA pin, RF_SMA under the connector
    n.series(complex(.02, n.w*env['via']*1e-9)); n.line(2.4)  # via, RF_SMA on the top
    n.stray(env['tvs']); n.pads(2)                       # D5, R62, C62
    n.series(n.zcap(100)); n.pads(1); n.cap('C53'); n.pads(1); n.line(1)
    n.ind('L52'); n.pads(1); n.cap('C52'); n.line(15.4)  # RF_COMBINED
    n.switch()                                           # U4
    if path == '315':
        n.line(8); n.pads(1); n.ind('L44'); n.pads(1); n.cap('C46'); n.line(1)
        n.pads(1); n.ind('L43'); n.pads(1); n.line(1)
        trap = complex(n.w*parts['L45']*1e-9/env['q'], n.w*(parts['L45'] + .9)*1e-9)
        if parts['C45']:
            n.shunt(trap + n.zcap(parts['C45']))
        n.pads(2); n.ind('L42'); n.pads(1); n.line(3.8)
    elif path == '433':
        n.line(2.7, 'thin'); n.pads(1); n.ind('L49'); n.pads(1); n.cap('C49'); n.line(1)
        n.pads(1); n.ind('L48'); n.pads(1); n.cap('C48'); n.line(1)
        n.pads(1); n.ind('L47'); n.pads(1); n.cap('C47'); n.line(1)
        n.pads(1); n.ind('L46'); n.pads(1); n.line(1.1, 'thin')
    else:
        n.line(9.9); n.cap('C51'); n.pads(1); n.ind('L51'); n.pads(1); n.line(1.5)
        n.cap('C50'); n.pads(1); n.ind('L50'); n.pads(1); n.line(5.4)
    n.switch()                                           # U3
    n.line(1.2, 'thin'); n.cap('C44'); n.pads(1); n.ind('L41'); n.pads(1); n.line(1)
    n.cap('C43'); n.pads(1); n.ind('L40'); n.pads(1); n.line(1.1)
    return n.z, n.gain


def mismatch_db(z, target):
    g = (z - target)/(z + target.conjugate())
    return -10*math.log10(max(1e-9, 1 - abs(g)**2))


def at_chip(mhz, parts, env):
    """(mismatch loss at the CC1101, total antenna-to-chip loss, S11 at balun)."""
    z, gain = chain(mhz, parts, env)
    s11 = abs((z - 50)/(z + 50))
    t = math.tan(math.radians(env['balun_deg']*mhz/900))
    d = 100*(2*z + 100j*t)/(100 + 2j*z*t)                # balun: 1:2 plus unknown length
    w = 2e6*math.pi*mhz
    d += 2*complex(.25, -1/(w*100e-12))                  # C40/C41
    d = 1/(1/d + 1j*w*(parts['C42'] + .3)*1e-12)           # C42 plus pads
    mm = mismatch_db(d, BANDS[mhz][1])
    return mm, mm - 10*math.log10(gain) + BALUN_LOSS_DB, 20*math.log10(max(s11, 1e-4))


def spread(rng, parts):
    env = dict(pad=rng.uniform(.06, .16), q=rng.uniform(28, 70), esr=rng.uniform(.1, .5),
               esl=rng.uniform(.25, .5), sw_r=rng.uniform(6, 12), sw_c=rng.uniform(.1, .45),
               tvs=NOMINAL['tvs']*rng.uniform(.7, 1.3), sma=rng.uniform(.4, 1.2), via=rng.uniform(.4, 1.),
               balun_deg=rng.uniform(0, 90))
    return {k: v*rng.uniform(.95, 1.05) for k, v in parts.items()}, env


def summary(parts, runs=2000, seed=1):
    out = {}
    for mhz in BANDS:
        rng, mm = random.Random(seed), []
        for _ in range(runs):
            mm.append(at_chip(mhz, *spread(rng, parts))[0])
        mm.sort()
        m, total, s11 = at_chip(mhz, parts, NOMINAL)
        out[f'{mhz:g}'] = {'mismatch_db': round(m, 2), 'mismatch_p95_db': round(mm[int(.95*runs)], 2),
                           'total_loss_db': round(total, 2), 'return_loss_at_balun_db': round(-s11, 1)}
    return out


def rejection(parts, others):
    """Loss at other frequencies relative to the carrier, in each band, dB."""
    out = {}
    for mhz in BANDS:
        def through(f):
            z, gain = chain(f, parts, NOMINAL, BANDS[mhz][0])
            return 10*math.log10(gain) - mismatch_db(z, complex(50))
        out[f'{mhz:g}'] = [round(through(mhz) - through(f), 1) for f in others(mhz)]
    return out


def report():
    return {'kind': 'SIMULATION_NOT_MEASUREMENT', 'borrowed_values': summary(BORROWED),
            'fitted_values': summary(FITTED),
            'harmonic_rejection_db': rejection(FITTED, lambda mhz: (2*mhz, 3*mhz)),
            'wifi_2450_mhz_rejection_db': rejection(FITTED, lambda mhz: (2450.,)),
            'fitted': {k: v for k, v in FITTED.items() if v}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--json', type=Path)
    args = ap.parse_args()
    r = report()
    for name in ('borrowed_values', 'fitted_values'):
        print(name.replace('_', ' '))
        for mhz, row in r[name].items():
            print(f"  {mhz:>7} MHz  mismatch {row['mismatch_db']:.2f} dB (95 % of spread below {row['mismatch_p95_db']:.2f})"
                  f"  antenna to chip {row['total_loss_db']:.1f} dB  return loss {row['return_loss_at_balun_db']:.0f} dB")
    print('harmonic rejection, 2nd and 3rd, dB:', r['harmonic_rejection_db'])
    print('rejection of 2450 MHz Wi-Fi, dB:', r['wifi_2450_mhz_rejection_db'])
    if args.json:
        args.json.write_text(json.dumps(r, indent=2) + '\n')


if __name__ == '__main__':
    main()
