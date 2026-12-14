"""Bearings and motion parts."""
from __future__ import annotations
import math
from ..geom import star
from .fasteners import hexagon
from .registry import choice, family, num
from .shapes import C, P, R, RR, U, line, ring, rot
KINDS = ['ball-bearing', 'flanged-bearing', 'linear-bearing', 'bushing', 'pulley', 'gear', 'sprocket', 'shaft-collar', 'flange-coupler', 'rigid-coupler', 'flex-coupler', 'leadscrew-nut']
NAMES = {'ball-bearing': 'Ball bearing', 'flanged-bearing': 'Flanged bearing', 'linear-bearing': 'Linear bearing', 'bushing': 'Bushing', 'pulley': 'Pulley (GT2)', 'gear': 'Gear', 'sprocket': 'Sprocket', 'shaft-collar': 'Shaft collar', 'flange-coupler': 'Flange coupler', 'rigid-coupler': 'Rigid coupler', 'flex-coupler': 'Flexible coupler', 'leadscrew-nut': 'Leadscrew nut'}
ALIASES = {'ball-bearing': ['bearing', '608', 'ball bearing', '608zz'], 'flanged-bearing': ['flange bearing', 'flanged bearing', 'f623'], 'linear-bearing': ['lm8uu', 'linear bearing', 'linear ball bearing'], 'bushing': ['bush', 'bushing', 'sleeve bearing', 'plain bearing'], 'pulley': ['gt2 pulley', 'timing pulley', 'idler'], 'gear': ['gear', 'cog', 'spur gear'], 'sprocket': ['sprocket', 'chain sprocket'], 'shaft-collar': ['shaft collar', 'set collar', 'collar'], 'flange-coupler': ['flange coupler', 'flange coupling', '5mm flange coupler'], 'rigid-coupler': ['rigid coupler', 'rigid coupling', 'shaft coupler'], 'flex-coupler': ['flex coupler', 'flexible coupling', 'helical coupler', 'spider coupling'], 'leadscrew-nut': ['lead screw nut', 'leadscrew nut', 't8 nut', 'anti-backlash nut']}

def gear_poly(n, ro=46, ri=36):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = math.pi / n
        for da, r in ((-0.5 * w, ri), (-0.34 * w, ro), (0.34 * w, ro), (0.5 * w, ri)):
            pts.append((50 + r * math.cos(a + da), 50 + r * math.sin(a + da)))
    return P(*pts)

@family('motion', 'Bearings and motion', 'Bearing / motion part', params=dict(kind=choice('ball-bearing', KINDS), teeth=num(12, 6, 24, 'int')), tags=['bearing', 'gear', 'coupler', 'motion'], aliases=['bearing'])
def motion(kind='ball-bearing', teeth=12):
    if kind == 'ball-bearing':
        g = ring(50, 50, 46, 14).difference(ring(50, 50, 35, 27))
        return U(g, *[C(50 + 31 * math.cos(a * math.pi / 4), 50 + 31 * math.sin(a * math.pi / 4), 5) for a in range(8)])
    if kind == 'flanged-bearing':
        return U(ring(50, 50, 46, 14).difference(ring(50, 50, 36, 30)), *[C(50 + 33 * math.cos(a * math.pi / 3), 50 + 33 * math.sin(a * math.pi / 3), 5) for a in range(6)])
    if kind == 'linear-bearing':
        g = RR(50, 50, 92, 50, 8)
        g = g.difference(R(14, 20, 20, 80)).difference(R(80, 20, 86, 80))
        return g.difference(R(10, 44, 90, 56))
    if kind == 'bushing':
        return U(R(30, 14, 70, 86), R(18, 14, 82, 28)).difference(R(42, 10, 58, 90))
    if kind == 'pulley':
        g = U(R(36, 24, 64, 76), R(14, 24, 86, 34), R(14, 66, 86, 76), R(36, 12, 64, 88))
        g = U(R(14, 12, 86, 24), R(14, 76, 86, 88), R(22, 24, 78, 76))
        for i in range(5):
            g = g
        return g.difference(R(44, 6, 56, 94))
    if kind == 'gear':
        return gear_poly(int(teeth)).difference(C(50, 50, 13))
    if kind == 'sprocket':
        n = int(teeth)
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            w = math.pi / n
            for da, r in ((-0.9 * w, 36), (0.0, 47), (0.9 * w, 36)):
                pts.append((50 + r * math.cos(a + da), 50 + r * math.sin(a + da)))
        return P(*pts).difference(C(50, 50, 12)).difference(C(0, 0, 0))
    if kind == 'shaft-collar':
        g = ring(50, 50, 44, 18).difference(R(46, 0, 54, 34))
        return U(ring(50, 50, 44, 18).difference(R(47, 0, 53, 34)), C(50, 88, 0)).difference(C(50, 92, 5))
    if kind == 'flange-coupler':
        return U(R(10, 70, 90, 88), R(28, 12, 72, 72)).difference(R(42, 6, 58, 94)).difference(C(20, 79, 3.5)).difference(C(80, 79, 3.5))
    if kind == 'rigid-coupler':
        g = RR(50, 50, 40, 90, 5).difference(R(44, 6, 56, 94))
        return g
    if kind == 'flex-coupler':
        g = RR(50, 50, 48, 90, 5)
        for i in range(4):
            y = 22 + i * 19
            g = g.difference(rot(R(10, y - 5, 90, y + 5), -20))
        return g
    if kind == 'leadscrew-nut':
        g = U(C(50, 50, 30), RR(50, 50, 92, 24, 2), RR(50, 50, 24, 92, 2))
        g = U(C(50, 50, 28), C(0, 0, 0))
        base = C(50, 50, 46)
        for a in (45, 135, 225, 315):
            pass
        base = base.difference(C(50, 50, 13))
        for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
            base = base.difference(C(50 + 33 * math.cos(a), 50 + 33 * math.sin(a), 5))
        return base
    return ring(50, 50, 46, 14)

def variants():
    out = [(k, NAMES[k], dict(kind=k)) for k in KINDS]
    for n in (8, 10, 12):
        out.append((f'gear-{n}', f'Gear, {n} teeth', dict(kind='gear', teeth=n)))
    for n in (9, 12, 16):
        out.append((f'sprocket-{n}', f'Sprocket, {n} teeth', dict(kind='sprocket', teeth=n)))
    return out
