"""Wiring, connectors, electronics and general hardware: bold silhouettes."""
from __future__ import annotations
import math
from shapely import affinity
from ..geom import star
from .fasteners import hexagon
from .registry import choice, family, num
from .shapes import C, P, R, RR, U, coil, line, move, ring, rot, zigzag
WIRING = {'ring-terminal': ('Ring terminal', ['ring terminal', 'ring connector', 'lug']), 'fork-terminal': ('Fork terminal', ['fork terminal', 'spade fork', 'u terminal']), 'spade-terminal': ('Spade terminal', ['spade terminal', 'spade connector', 'female spade']), 'butt-connector': ('Butt connector', ['butt splice', 'butt connector', 'splice']), 'bullet-terminal': ('Bullet terminal', ['bullet connector', 'bullet terminal']), 'blade-terminal': ('Blade terminal', ['blade terminal', 'quick connect', 'faston']), 'ferrule': ('Wire ferrule', ['ferrule', 'bootlace ferrule', 'cord end']), 'jst': ('JST connector', ['jst', 'jst xh', 'jst ph', 'jst sh', 'jst vh']), 'dupont': ('Dupont connector', ['dupont', 'jumper', '2.54 header', 'pin header']), 'molex': ('Molex connector', ['molex', 'molex mini-fit', 'molex kk']), 'deutsch': ('Deutsch connector', ['deutsch', 'dt connector', 'deutsch dt']), 'xt': ('XT connector', ['xt30', 'xt60', 'xt90', 'amass']), 'anderson': ('Anderson Powerpole', ['anderson', 'powerpole', 'anderson powerpole']), 'wago': ('WAGO lever connector', ['wago', 'lever nut', 'lever connector']), 'screw-terminal': ('Screw terminal block', ['screw terminal', 'terminal block']), 'barrel-jack': ('Barrel jack', ['barrel jack', 'dc jack', 'dc plug', 'power jack']), 'usb': ('USB connector', ['usb', 'usb-a', 'usb-b', 'usb-c', 'micro usb', 'usb c']), 'rj45': ('RJ45 / Ethernet', ['rj45', 'ethernet', 'lan']), 'banana': ('Banana plug', ['banana plug', 'banana jack']), 'heat-shrink': ('Heat shrink tubing', ['heat shrink', 'heatshrink', 'shrink tube']), 'zip-tie': ('Zip tie', ['zip tie', 'cable tie', 'tie wrap']), 'wire': ('Wire', ['wire', 'cable', 'hookup wire']), 'fuse': ('Blade fuse', ['fuse', 'blade fuse', 'automotive fuse']), 'relay': ('Relay', ['relay', 'automotive relay'])}
WIRING_PARAMS = dict(kind=choice('ring-terminal', list(WIRING)), pins=num(3, 1, 8, 'int'), series=choice('xh', ['xh', 'ph', 'sh', 'vh', 'xt30', 'xt60', 'xt90', 'a', 'b', 'c', 'micro']))

@family('wiring', 'Wiring', 'Wiring part', params=WIRING_PARAMS, tags=['wire', 'connector', 'terminal', 'electrical'], aliases=['connector'])
def wiring(kind='ring-terminal', pins=3, series='xh'):
    if kind == 'ring-terminal':
        return U(ring(24, 50, 22, 9), R(40, 36, 62, 64), R(60, 30, 94, 70))
    if kind == 'fork-terminal':
        return U(ring(24, 50, 22, 9).difference(R(0, 41, 26, 59)), R(40, 36, 62, 64), R(60, 30, 94, 70))
    if kind == 'spade-terminal':
        return U(R(4, 32, 34, 68), R(34, 38, 58, 62), R(56, 30, 94, 70))
    if kind == 'butt-connector':
        return U(R(4, 38, 40, 62), RR(50, 50, 40, 40, 4), R(60, 38, 96, 62)).difference(R(46, 20, 54, 80))
    if kind == 'bullet-terminal':
        return U(P((4, 50), (22, 36), (46, 36), (46, 64), (22, 64)), R(44, 30, 94, 70))
    if kind == 'blade-terminal':
        return U(R(4, 38, 40, 62), R(38, 30, 66, 70), R(66, 28, 96, 72))
    if kind == 'ferrule':
        return U(R(4, 42, 26, 58), R(24, 32, 94, 68)).difference(R(88, 41, 100, 59))
    if kind == 'jst':
        n = int(pins)
        w = min(92, 24 + 14 * n)
        body = RR(50, 52, w, 44, 3).difference(R(50 - w / 2 + 8, 46, 50 + w / 2 - 8, 90)).difference(R(50 - 10, 68, 50 + 10, 100) if series == 'vh' else R(0, 0, 0, 0))
        g = U(body, *[R(50 - w / 2 + 12 + i * (w - 24) / max(n - 1, 1) - 5, 18, 50 - w / 2 + 12 + i * (w - 24) / max(n - 1, 1) + 5, 34) for i in range(n)]) if n > 1 else U(body, R(47, 18, 53, 34))
        return U(g, R(50 - w / 2, 30, 50 + w / 2, 34))
    if kind == 'dupont':
        n = int(pins)
        w = min(90, 18 * n + 8)
        g = RR(50, 55, w, 34, 3)
        for i in range(n):
            x = 50 - w / 2 + 13 + i * (w - 26) / max(n - 1, 1)
            g = U(g, R(x - 5, 14, x + 5, 40), R(x - 5, 70, x + 5, 86))
        return g
    if kind == 'molex':
        n = max(1, int(pins))
        w = min(92, 28 * n + 8)
        g = RR(50, 50, w, 56, 3)
        pitch = (w - 16) / n
        for i in range(n):
            cx = 50 - w / 2 + 8 + pitch * (i + 0.5)
            g = g.difference(R(cx - 6, 34, cx + 6, 66))
        return g
    if kind == 'deutsch':
        return U(ring(50, 50, 44, 30), R(36, 2, 64, 22), *[C(50 + 14 * math.cos(a), 50 + 14 * math.sin(a), 8) for a in (0, 2.1, 4.2)])
    if kind == 'xt':
        s = {'xt30': 0.55, 'xt60': 0.8, 'xt90': 1.0}.get(series, 0.8)
        w, h = (60 + 30 * s, 44 + 26 * s)
        body = P((50 - w / 2, 50 - h / 2), (50 + w / 2, 50 - h / 2), (50 + w / 2, 50 + h / 2 - 14), (50 + w / 2 - 14, 50 + h / 2), (50 - w / 2, 50 + h / 2))
        return body.difference(C(50 - w / 4 + 2, 50, 7 + 3 * s)).difference(C(50 + w / 4 - 2, 50, 7 + 3 * s))
    if kind == 'anderson':
        return U(RR(30, 50, 42, 60, 3).difference(C(30, 50, 8)), RR(72, 50, 38, 60, 3).difference(R(66, 38, 80, 62)))
    if kind == 'wago':
        body = RR(50, 40, 88, 50, 4)
        lever = P((10, 62), (36, 62), (36, 88), (10, 88))
        return U(body, lever, P((64, 62), (90, 62), (90, 88), (64, 88))).difference(R(14, 30, 86, 38))
    if kind == 'screw-terminal':
        n = max(2, int(pins))
        w = min(92, 28 * n)
        g = RR(50, 50, w, 56, 3)
        for i in range(n):
            x = 50 - w / 2 + w / n * (i + 0.5)
            g = g.difference(C(x, 62, 8))
            g = g.difference(R(x - 7, 14, x + 7, 36))
        return g
    if kind == 'barrel-jack':
        return U(ring(50, 50, 42, 26), C(50, 50, 8), R(44, 4, 56, 24))
    if kind == 'usb':
        if series == 'c':
            return RR(50, 50, 90, 34, 15).difference(RR(50, 50, 70, 12, 5))
        if series == 'micro':
            return P((8, 30), (92, 30), (92, 56), (80, 70), (20, 70), (8, 56)).difference(R(22, 40, 78, 52))
        if series == 'b':
            return P((16, 20), (84, 20), (84, 62), (70, 80), (30, 80), (16, 62)).difference(R(30, 34, 70, 46))
        return RR(50, 50, 88, 50, 3).difference(R(14, 42, 86, 52)).difference(R(0, 0, 0, 0))
    if kind == 'rj45':
        return RR(50, 52, 86, 72, 4).difference(R(26, 20, 74, 64)).difference(R(42, 6, 58, 20))
    if kind == 'banana':
        return U(R(30, 4, 70, 40), P((38, 40), (62, 40), (58, 90), (42, 90)))
    if kind == 'heat-shrink':
        return RR(50, 50, 90, 44, 6).difference(R(8, 40, 92, 60))
    if kind == 'zip-tie':
        head = RR(78, 50, 30, 32, 4).difference(R(70, 40, 100, 60))
        return U(head, R(2, 42, 66, 58), line([(66, 44), (86, 22), (62, 14)], 12))
    if kind == 'wire':
        pts = [(6 + 88 * i / 30, 50 + 22 * math.sin(i / 30 * 2 * math.pi)) for i in range(31)]
        return U(line(pts, 14), C(0, 0, 0))
    if kind == 'fuse':
        return U(P((20, 30), (80, 30), (74, 84), (26, 84)).difference(R(40, 50, 60, 76)), R(26, 6, 40, 32), R(60, 6, 74, 32))
    if kind == 'relay':
        return U(RR(50, 52, 76, 70, 4).difference(RR(50, 56, 44, 40, 2)), R(16, 4, 28, 18), R(72, 4, 84, 18), R(44, 86, 56, 98))
    return R(10, 40, 90, 60)

def wiring_variants():
    out = []
    for k, (nm, _) in WIRING.items():
        if k == 'jst':
            for s in ('xh', 'ph', 'sh', 'vh'):
                for p in (2, 3, 4):
                    out.append((f'jst-{s}-{p}', f'JST {s.upper()} {p}-pin', dict(kind=k, series=s, pins=p)))
        elif k == 'xt':
            for s in ('xt30', 'xt60', 'xt90'):
                out.append((f'xt-{s}', s.upper(), dict(kind=k, series=s)))
        elif k == 'usb':
            for s in ('a', 'b', 'c', 'micro'):
                out.append((f'usb-{s}', f'USB {s.upper()}' if s != 'micro' else 'Micro USB', dict(kind=k, series=s)))
        elif k in ('dupont', 'molex', 'screw-terminal'):
            for p in (2, 3, 4):
                out.append((f'{k}-{p}', f'{nm}, {p}-pin', dict(kind=k, pins=p)))
        else:
            out.append((k, nm, dict(kind=k)))
    return out
ELEC = {'resistor': ('Resistor', ['resistor', 'ohm']), 'capacitor': ('Capacitor', ['capacitor', 'cap', 'electrolytic']), 'led': ('LED', ['led', 'light emitting diode']), 'diode': ('Diode', ['diode', 'rectifier']), 'transistor': ('Transistor', ['transistor', 'mosfet', 'bjt', 'to-92']), 'ic': ('IC (DIP)', ['ic', 'chip', 'dip', 'integrated circuit']), 'mcu-board': ('MCU board', ['arduino', 'esp32', 'mcu', 'microcontroller', 'dev board', 'pico']), 'servo': ('Servo', ['servo', 'rc servo', 'sg90']), 'motor': ('Motor', ['motor', 'dc motor', 'stepper', 'nema17']), 'battery': ('Battery', ['battery', 'cell', 'lipo', '18650']), 'switch': ('Switch', ['switch', 'toggle', 'toggle switch']), 'button': ('Push button', ['button', 'pushbutton', 'tact switch']), 'potentiometer': ('Potentiometer', ['potentiometer', 'pot', 'trimmer']), 'sensor': ('Sensor', ['sensor', 'module'])}

@family('electronics', 'Electronics', 'Electronic part', params=dict(kind=choice('resistor', list(ELEC)), pins=num(8, 4, 16, 'int')), tags=['electronics', 'component'], aliases=['component'])
def electronics(kind='resistor', pins=8):
    if kind == 'resistor':
        return U(RR(50, 50, 54, 32, 12), R(2, 44, 26, 56), R(74, 44, 98, 56))
    if kind == 'capacitor':
        return U(RR(50, 52, 50, 66, 8).difference(R(34, 20, 44, 80)), R(36, 6, 44, 24), R(56, 10, 64, 24))
    if kind == 'led':
        return U(C(50, 66, 28).union(R(22, 38, 78, 66)), R(18, 32, 82, 40), R(34, 6, 46, 34), R(54, 6, 66, 34))
    if kind == 'diode':
        return U(P((20, 20), (80, 20), (50, 76)).difference(P((38, 32), (62, 32), (50, 52))), R(16, 76, 84, 86), R(44, 4, 56, 24), R(44, 86, 56, 98))
    if kind == 'transistor':
        return U(C(50, 66, 30).intersection(R(0, 40, 100, 100)).union(R(20, 36, 80, 66)), R(24, 6, 33, 38), R(46, 6, 55, 38), R(68, 6, 77, 38)).difference(R(0, 0, 0, 0))
    if kind == 'ic':
        n = max(2, int(pins) // 2)
        body = RR(50, 50, 56, 74, 3).difference(C(50, 82, 7))
        for i in range(n):
            y = 18 + i * (64 / max(n - 1, 1))
            body = U(body, R(18, y - 4, 24, y + 4), R(76, y - 4, 82, y + 4))
        return body
    if kind == 'mcu-board':
        return U(RR(50, 50, 44, 92, 4).difference(RR(50, 30, 20, 20, 1)), R(40, 84, 60, 98))
    if kind == 'servo':
        body = RR(40, 50, 56, 40, 3)
        ears = U(R(2, 42, 14, 58), R(66, 42, 78, 58)).difference(C(8, 50, 2.5))
        return U(body, R(2, 44, 16, 56), R(64, 44, 78, 56), C(86, 50, 10), R(76, 46, 98, 54))
    if kind == 'motor':
        return U(RR(42, 50, 66, 62, 6).difference(R(10, 40, 18, 60)), R(70, 42, 94, 58), R(0, 0, 0, 0))
    if kind == 'battery':
        return U(RR(46, 50, 80, 50, 5).difference(R(28, 38, 36, 62)), R(86, 38, 98, 62))
    if kind == 'switch':
        return U(RR(50, 36, 70, 36, 4), P((42, 50), (58, 50), (66, 90), (34, 90)), R(0, 0, 0, 0))
    if kind == 'button':
        return U(RR(50, 50, 70, 70, 6).difference(RR(50, 50, 44, 44, 20)), C(50, 50, 16), R(0, 0, 0, 0))
    if kind == 'potentiometer':
        return U(C(50, 56, 38).difference(R(47, 56, 53, 94)), R(26, 6, 34, 20), R(46, 6, 54, 20), R(66, 6, 74, 20))
    if kind == 'sensor':
        return RR(50, 50, 88, 60, 5).difference(C(50, 50, 18)).__or__(C(50, 50, 8))
    return R(10, 40, 90, 60)

def electronics_variants():
    out = [(k, v[0], dict(kind=k)) for k, v in ELEC.items() if k != 'ic']
    for p in (8, 14, 16):
        out.append((f'ic-dip{p}', f'IC DIP-{p}', dict(kind='ic', pins=p)))
    return out
GEN = {'wrench': ('Wrench', ['wrench', 'spanner', 'tool']), 'screwdriver': ('Screwdriver', ['screwdriver']), 'hammer': ('Hammer', ['hammer', 'mallet']), 'pliers': ('Pliers', ['pliers', 'needle nose', 'cutter']), 'tape-roll': ('Tape roll', ['tape', 'adhesive tape', 'kapton', 'masking tape']), 'glue': ('Adhesive tube', ['glue', 'adhesive', 'cyanoacrylate', 'epoxy', 'superglue']), 'drill-bit': ('Drill bit', ['drill bit', 'drill', 'bit']), 'blade': ('Blade', ['blade', 'knife', 'razor', 'utility blade']), 'magnet': ('Magnet', ['magnet', 'horseshoe magnet']), 'spring': ('Spring', ['spring', 'compression spring', 'coil spring']), 'hook': ('Hook', ['hook', 'cup hook', 'j hook']), 'hinge': ('Hinge', ['hinge', 'butt hinge']), 'bracket': ('Bracket', ['bracket', 'l bracket', 'angle bracket', 'corner brace']), 'clip': ('Clip', ['clip', 'spring clip', 'cable clip']), 'rivet': ('Rivet', ['rivet', 'pop rivet', 'blind rivet']), 'nail': ('Nail', ['nail', 'brad', 'tack']), 'dowel': ('Dowel', ['dowel', 'wooden dowel', 'dowel pin']), 'pin': ('Pin', ['pin', 'roll pin', 'clevis pin', 'taper pin']), 'saw': ('Saw', ['saw', 'hacksaw', 'handsaw']), 'tape-measure': ('Tape measure', ['tape measure', 'measuring tape']), 'file': ('File', ['file', 'rasp']), 'allen-key': ('Allen key', ['allen key', 'hex key', 'l-key']), 'bolt-cutter': ('Cutter', ['cutter', 'snips', 'side cutters', 'dikes']), 'tweezers': ('Tweezers', ['tweezers']), 'zipper-bag': ('Parts bag', ['bag', 'parts bag', 'zip bag']), 'grommet': ('Grommet', ['grommet', 'eyelet'])}

@family('general', 'General', 'General hardware', params=dict(kind=choice('wrench', list(GEN))), tags=['tool', 'hardware', 'general'], aliases=['tool'])
def general(kind='wrench'):
    if kind == 'wrench':
        head = U(C(78, 74, 20)).difference(rot(R(70, 70, 100, 82), 40))
        return U(head, line([(12, 14), (66, 68)], 16))
    if kind == 'screwdriver':
        return rot(U(RR(50, 22, 26, 44, 8), R(45, 40, 55, 80), P((45, 80), (55, 80), (59, 96), (41, 96))), 40)
    if kind == 'hammer':
        return rot(U(R(42, 6, 58, 70), RR(50, 80, 70, 22, 3), R(14, 70, 30, 90)), 35)
    if kind == 'pliers':
        return U(line([(30, 6), (46, 52)], 13), line([(70, 6), (54, 52)], 13), line([(46, 50), (34, 92)], 12), line([(54, 50), (66, 92)], 12), C(50, 52, 10))
    if kind == 'tape-roll':
        return ring(50, 50, 44, 22)
    if kind == 'glue':
        return rot(U(P((38, 6), (62, 6), (60, 76), (40, 76)), R(40, 76, 60, 94), R(46, 90, 54, 98), R(34, 2, 66, 14)), 30)
    if kind == 'drill-bit':
        g = U(R(41, 4, 59, 38), R(0, 0, 0, 0))
        spiral = U(*[line([(40, 44 + i * 16), (60, 54 + i * 16)], 11) for i in range(3)])
        return rot(U(R(42, 4, 58, 34), spiral, P((42, 86), (58, 86), (50, 98))), 35)
    if kind == 'blade':
        return rot(P((14, 40), (86, 40), (86, 60), (30, 60)).difference(C(0, 0, 0)), 0)
    if kind == 'magnet':
        g = ring(50, 50, 44, 20).difference(R(34, 0, 66, 40))
        return U(g, R(6, 6, 34, 28), R(66, 6, 94, 28)).difference(R(0, 0, 0, 0))
    if kind == 'spring':
        return rot(coil(10, 90, 50, 22, 3, 12), 0)
    if kind == 'hook':
        return U(line([(50, 94), (50, 36)], 14), ring(66, 36, 26, 12).intersection(R(0, 0, 100, 36)).union(R(0, 0, 0, 0)), line([(50, 94), (50, 30)], 14))
    if kind == 'hinge':
        return U(R(8, 12, 44, 88), R(56, 12, 92, 88), R(40, 8, 60, 92)).difference(C(26, 28, 5)).difference(C(26, 72, 5)).difference(C(74, 28, 5)).difference(C(74, 72, 5)).difference(R(0, 0, 0, 0))
    if kind == 'bracket':
        return U(R(10, 10, 26, 90), R(10, 10, 90, 26), P((26, 26), (26, 66), (66, 26)))
    if kind == 'clip':
        return U(ring(50, 56, 40, 24).difference(R(24, 0, 76, 40)), R(10, 20, 26, 56), R(74, 20, 90, 56))
    if kind == 'rivet':
        return U(R(42, 4, 58, 70), RR(50, 80, 62, 16, 5))
    if kind == 'nail':
        return U(P((45, 12), (55, 12), (55, 80), (45, 80)), P((45, 12), (55, 12), (50, 0)), R(28, 80, 72, 94))
    if kind == 'dowel':
        return rot(R(38, 4, 62, 96), 30)
    if kind == 'pin':
        return rot(U(R(42, 4, 58, 84), C(50, 84, 14)).difference(C(50, 84, 5)), 25)
    if kind == 'saw':
        teeth = [(8, 34)] + [(8 + i * 10, 34 - (6 if i % 2 else 0)) for i in range(1, 9)]
        body = P((8, 36), (92, 60), (92, 78), (8, 52))
        return U(P((6, 52), (94, 66), (94, 84), (6, 70)), *[P((8 + i * 12, 53 + i * 1.5), (18 + i * 12, 55 + i * 1.5), (13 + i * 12, 40 + i * 1.5)) for i in range(7)])
    if kind == 'tape-measure':
        return U(RR(46, 50, 70, 70, 14).difference(C(46, 50, 14)), R(70, 12, 98, 28))
    if kind == 'file':
        return rot(U(P((40, 94), (60, 94), (56, 40), (44, 40)), RR(50, 26, 22, 44, 6), *[R(40, 52 + i * 11, 60, 56 + i * 11) for i in range(0)]), 30)
    if kind == 'allen-key':
        return line([(18, 90), (18, 22), (80, 22)], 14)
    if kind == 'bolt-cutter':
        return U(line([(26, 94), (60, 38)], 12), line([(74, 94), (40, 38)], 12), P((60, 38), (72, 6), (82, 12), (66, 44)), P((40, 38), (28, 6), (18, 12), (34, 44)), C(50, 40, 8))
    if kind == 'tweezers':
        return U(line([(34, 8), (46, 92)], 12), line([(66, 8), (54, 92)], 12), R(40, 84, 60, 96))
    if kind == 'zipper-bag':
        return U(RR(50, 46, 76, 80, 4).difference(R(20, 70, 80, 76)).difference(RR(50, 36, 36, 20, 4)), R(0, 0, 0, 0))
    if kind == 'grommet':
        return ring(50, 50, 44, 18).difference(ring(50, 50, 34, 28))
    return R(10, 40, 90, 60)

def general_variants():
    return [(k, v[0], dict(kind=k)) for k, v in GEN.items()]
