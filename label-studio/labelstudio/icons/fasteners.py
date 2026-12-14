"""Screws, bolts, nuts, washers, rings. All drawn as bold silhouettes in a 0..100 box."""
from __future__ import annotations
import math
from shapely import affinity
from ..geom import regpoly, star
from .registry import choice, family, flag, num
from .shapes import C, P, R, RR, U, hexagon, line, move, ring, rot
HEADS = ['hex', 'socket-cap', 'button', 'flat', 'pan', 'truss', 'set', 'shoulder', 'wood', 'self-tapping', 'machine', 'thumb', 'carriage', 'eye', 'u-bolt', 'rod', 'stud']
DRIVES = ['none', 'phillips', 'slotted', 'torx', 'allen', 'pozidriv', 'square', 'tamper']
LENGTHS = {'short': 0.5, 'medium': 0.75, 'long': 1.0}
HEAD_NAMES = {'hex': 'Hex bolt', 'socket-cap': 'Socket cap screw', 'button': 'Button head screw', 'flat': 'Flat head (countersunk) screw', 'pan': 'Pan head screw', 'truss': 'Truss head screw', 'set': 'Set screw', 'shoulder': 'Shoulder screw', 'wood': 'Wood screw', 'self-tapping': 'Self-tapping screw', 'machine': 'Machine screw', 'thumb': 'Thumb screw', 'carriage': 'Carriage bolt', 'eye': 'Eye bolt', 'u-bolt': 'U-bolt', 'rod': 'Threaded rod', 'stud': 'Stud'}
HEAD_ALIASES = {'hex': ['hex bolt', 'hex head', 'bolt'], 'socket-cap': ['shcs', 'cap screw', 'allen screw', 'socket head'], 'button': ['bhcs', 'button head', 'button cap'], 'flat': ['countersunk', 'csk', 'flat head', 'fhcs'], 'pan': ['pan head', 'phillips screw'], 'truss': ['truss head'], 'set': ['grub screw', 'set screw'], 'shoulder': ['shoulder bolt', 'stripper bolt'], 'wood': ['wood screw', 'deck screw'], 'self-tapping': ['sheet metal screw', 'tek', 'self tapper'], 'machine': ['machine screw'], 'thumb': ['thumbscrew', 'wing screw'], 'carriage': ['carriage bolt', 'coach bolt'], 'eye': ['eye bolt', 'eyebolt'], 'u-bolt': ['u bolt', 'ubolt'], 'rod': ['threaded rod', 'all-thread', 'allthread'], 'stud': ['stud', 'double end stud']}
ALLOWED = {'hex': ['none'], 'socket-cap': ['allen', 'torx', 'square', 'tamper'], 'button': ['allen', 'torx', 'tamper'], 'flat': ['phillips', 'slotted', 'torx', 'allen', 'pozidriv', 'square', 'tamper'], 'pan': ['phillips', 'slotted', 'torx', 'pozidriv', 'square', 'tamper'], 'truss': ['phillips', 'slotted', 'pozidriv', 'torx'], 'set': ['allen', 'slotted', 'torx', 'square'], 'shoulder': ['allen'], 'wood': ['phillips', 'slotted', 'torx', 'pozidriv', 'square'], 'self-tapping': ['phillips', 'pozidriv', 'torx', 'slotted'], 'machine': ['phillips', 'slotted', 'pozidriv', 'torx'], 'thumb': ['none'], 'carriage': ['none'], 'eye': ['none'], 'u-bolt': ['none'], 'rod': ['none'], 'stud': ['none']}

def _cut(drive: str, top: float, hw: float):
    """Drive section, cut into a head whose top is at y=top and half-width hw."""
    k = min(1.0, (hw - 5) / 11.0)
    if drive == 'allen':
        return R(50 - 9 * k, top - 9, 50 + 9 * k, top + 2)
    if drive == 'torx':
        return P((50 - 9 * k, top + 2), (50 + 9 * k, top + 2), (50 + 6 * k, top - 8), (50 - 6 * k, top - 8))
    if drive == 'phillips':
        return P((50 - 9 * k, top + 2), (50 + 9 * k, top + 2), (50 + 3.5, top - 10), (50 - 3.5, top - 10))
    if drive == 'pozidriv':
        return P((50 - 9 * k, top + 2), (50 + 9 * k, top + 2), (50 + 9 * k, top - 3), (50 + 4, top - 10), (50 - 4, top - 10), (50 - 9 * k, top - 3))
    if drive == 'slotted':
        return R(50 - 5, top - 8, 50 + 5, top + 2)
    if drive == 'square':
        return R(50 - 7 * k, top - 11, 50 + 7 * k, top + 2)
    if drive == 'tamper':
        return U(R(50 - 11 * k, top - 8, 50 - 4, top + 2), R(50 + 4, top - 8, 50 + 11 * k, top + 2))
    return None

def _threaded(x, y0, y1, sw, pitch=17.0, depth=4.5):
    """Shank polygon from y0..y1 with V thread teeth on both sides."""
    ys = []
    y = y1
    while y > y0 + 1:
        ys.append(y)
        y -= pitch / 2
    ys.append(y0)
    left, right = ([], [])
    for i, yy in enumerate(ys):
        d = depth if i % 2 else 0.0
        left.append((x - sw + d, yy))
        right.append((x + sw - d, yy))
    return P(*left + right[::-1])

def _shank(x, y0, y1, sw, thread):
    if thread == 'none' or y1 - y0 < 18:
        return R(x - sw, y0, x + sw, y1)
    return _threaded(x, y0, y1, sw)

def _tip(x, y, sw, length=14):
    return P((x - sw, y + 0.5), (x + sw, y + 0.5), (x, y - length))

@family('screw', 'Screws and bolts', 'Screw / bolt (side view)', params=dict(head=choice('pan', HEADS), drive=choice('phillips', DRIVES), length=choice('medium', list(LENGTHS)), thread=choice('coarse', ['none', 'coarse']), angle=num(45, -90, 90)), tags=['screw', 'bolt', 'fastener', 'hardware'], aliases=['machine screw', 'bolt'])
def screw(head='pan', drive='phillips', length='medium', thread='coarse', angle=45):
    L = 100.0 * LENGTHS.get(length, 0.75)
    L = max(L, 52.0)
    x = 50.0
    sw = 9.0
    top = L
    thr = thread
    if head == 'hex':
        hh, hw = (14, 24)
        h = P((x - hw + 3, top), (x + hw - 3, top), (x + hw, top - 3), (x + hw, top - hh), (x - hw, top - hh), (x - hw, top - 3))
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'socket-cap':
        hh, hw = (24, 21)
        h = RR(x, top - hh / 2, 2 * hw, hh, 2.5)
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'button':
        hh, hw = (14, 24)
        h = U(R(x - hw, top - hh, x + hw, top - hh + 4), C(x, top - hh + 4, hw).intersection(R(0, top - hh + 4, 100, 100)).buffer(0).intersection(R(x - hw, top - hh + 4, x + hw, top)))
        h = U(R(x - hw, top - hh, x + hw, top - hh + 3), affinity.scale(C(x, top - hh + 3, hw), 1, (hh - 3) / hw, origin=(x, top - hh + 3)).intersection(R(0, top - hh + 3, 100, 200)))
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'flat':
        hh, hw = (15, 26)
        h = P((x - hw, top), (x + hw, top), (x + sw + 1, top - hh), (x - sw - 1, top - hh))
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head in ('pan', 'machine', 'self-tapping'):
        hh, hw = (18, 24)
        h = U(RR(x, top - hh / 2, 2 * hw, hh, 7), R(x - hw, top - hh, x + hw, top - hh + 6))
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'truss':
        hh, hw = (11, 34)
        h = U(R(x - hw, top - hh, x + hw, top - hh + 3), affinity.scale(C(x, top - hh + 3, hw), 1, (hh - 3) / hw, origin=(x, top - hh + 3)).intersection(R(0, top - hh + 3, 100, 200)))
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'set':
        sw = 13
        hh, hw = (0, sw)
        h = RR(x, top - 3, 2 * sw, 8, 2)
        sh = _shank(x, 0, top - 2, sw, thr)
    elif head == 'shoulder':
        hh, hw = (22, 21)
        h = RR(x, top - hh / 2, 2 * hw, hh, 2.5)
        shoulder = R(x - 14, top * 0.38, x + 14, top - hh + 1)
        sh = U(shoulder, _shank(x, 0, top * 0.38 + 1, 9, thr))
    elif head == 'wood':
        hh, hw = (14, 26)
        h = P((x - hw, top), (x + hw, top), (x + sw + 1, top - hh), (x - sw - 1, top - hh))
        sh = U(_shank(x, 14, top - hh + 1, sw, thr), _tip(x, 14, sw))
        sh = U(sh, _tip(x, 14, sw))
    elif head == 'thumb':
        hh, hw = (22, 28)
        body = RR(x, top - hh / 2, 2 * hw, hh, 5)
        for i in range(-2, 3):
            body = body.difference(R(x + i * 11 - 2.5, top - hh - 1, x + i * 11 + 2.5, top - hh + 6))
        h = body
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    elif head == 'carriage':
        hh, hw = (16, 26)
        h = U(R(x - hw, top - 4, x + hw, top - 4), affinity.scale(C(x, top - 6, hw), 1, 0.5, origin=(x, top - 6)).intersection(R(0, top - 6, 100, 200)))
        neck = R(x - 13, top - 24, x + 13, top - 6)
        sh = U(neck, _shank(x, 0, top - 22, sw, thr))
        h = U(h, neck)
    elif head == 'eye':
        hw = 22
        h = ring(x, top - 20, 22, 10)
        sh = U(R(x - 13, top - 42, x + 13, top - 36), _shank(x, 0, top - 38, sw, thr))
    elif head == 'u-bolt':
        w = 40
        h = U(ring(50, 70, 24, 10).intersection(R(0, 70, 100, 100)), R(50 - 24, 20, 50 - 10, 70), R(50 + 10, 20, 50 + 24, 70))
        sh = U(_shank(50 - 17, 0, 24, 7, thr), _shank(50 + 17, 0, 24, 7, thr))
        g = U(h, sh)
        return rot(g, angle) if angle else g
    elif head == 'rod':
        return rot(_shank(50, 0, top, 10, 'coarse'), angle) if angle else _shank(50, 0, top, 10, 'coarse')
    elif head == 'stud':
        g = U(_threaded(50, 0, top * 0.34, 10), R(40, top * 0.33, 60, top * 0.67), _threaded(50, top * 0.66, top, 10))
        return rot(g, angle) if angle else g
    else:
        hh, hw = (16, 24)
        h = RR(x, top - hh / 2, 2 * hw, hh, 3)
        sh = _shank(x, 0, top - hh + 1, sw, thr)
    g = U(h, sh)
    if head == 'self-tapping':
        g = U(g, _tip(x, 0, sw, 12))
    cut = _cut(drive, top, hw if hw else 10) if head not in ('thumb', 'carriage', 'eye', 'u-bolt', 'rod', 'stud', 'hex') else None
    if cut is not None and head != 'hex':
        g = g.difference(cut)
    if head == 'hex' and drive != 'none':
        c = _cut(drive, top, hw)
        if c is not None:
            g = g.difference(c)
    return rot(g, angle) if angle else g

def _plan_cut(drive, r):
    if drive == 'slotted':
        return R(50 - r * 0.92, 50 - 5.5, 50 + r * 0.92, 50 + 5.5)
    if drive == 'phillips':
        a = r * 0.72
        return U(R(50 - a, 50 - 4.5, 50 + a, 50 + 4.5), R(50 - 4.5, 50 - a, 50 + 4.5, 50 + a))
    if drive == 'pozidriv':
        a = r * 0.72
        b = r * 0.5
        return U(R(50 - a, 50 - 4.5, 50 + a, 50 + 4.5), R(50 - 4.5, 50 - a, 50 + 4.5, 50 + a), rot(R(50 - b, 50 - 3, 50 + b, 50 + 3), 45), rot(R(50 - b, 50 - 3, 50 + b, 50 + 3), -45))
    if drive == 'torx':
        return star(50, 50, r * 0.58, r * 0.4, 6, math.pi / 2).buffer(1.5, resolution=4).buffer(-1.0)
    if drive == 'allen':
        return hexagon(50, 50, r * 0.58)
    if drive == 'square':
        return R(50 - r * 0.42, 50 - r * 0.42, 50 + r * 0.42, 50 + r * 0.42)
    if drive == 'tamper':
        return hexagon(50, 50, r * 0.6).difference(C(50, 50, 5.5))
    return None

@family('screw-top', 'Screws and bolts', 'Screw head (top view)', params=dict(head=choice('round', ['round', 'hex', 'flat', 'button']), drive=choice('phillips', DRIVES)), tags=['screw', 'head', 'drive', 'top view'], aliases=['screw head', 'drive type'])
def screw_top(head='round', drive='phillips'):
    r = 46
    if head == 'hex':
        base = hexagon(50, 50, r)
    else:
        base = C(50, 50, r)
    if head == 'flat':
        base = base.difference(ring(50, 50, r - 10, r - 10 - 10))
        base = U(base, C(50, 50, r - 10 - 10 - 0.1))
    if head == 'button':
        base = base.difference(ring(50, 50, r - 10, r - 10 - 10))
        base = U(base, C(50, 50, r - 19.1))
    c = _plan_cut(drive, r * (0.62 if head in ('flat', 'button') else 1.0))
    return base.difference(c) if c is not None else base

def _screw_variants():
    out = []
    for h in HEADS:
        for d in ALLOWED[h]:
            for ln in ['short', 'medium', 'long'] if h not in ('thumb', 'rod', 'stud') else ['medium']:
                nm = HEAD_NAMES[h] + (f', {d}' if d != 'none' else '') + f' ({ln})'
                out.append((f'{h}-{d}-{ln}', nm, dict(head=h, drive=d, length=ln)))
    return out
NUTS = ['hex', 'nyloc', 'flange', 'wing', 'cap', 'square', 't-nut', 'heat-set', 'coupling', 'lock', 'jam', 'castle', 'weld']
NUT_NAMES = {'hex': 'Hex nut', 'nyloc': 'Nyloc nut', 'flange': 'Flange nut', 'wing': 'Wing nut', 'cap': 'Cap (acorn) nut', 'square': 'Square nut', 't-nut': 'T-nut', 'heat-set': 'Heat-set insert', 'coupling': 'Coupling nut', 'lock': 'Lock nut', 'jam': 'Jam nut', 'castle': 'Slotted / castle nut', 'weld': 'Weld nut'}
NUT_ALIASES = {'hex': ['hex nut', 'nut'], 'nyloc': ['nylon lock nut', 'nylock', 'nyloc'], 'flange': ['flange nut', 'serrated flange nut'], 'wing': ['wing nut', 'butterfly nut'], 'cap': ['acorn nut', 'cap nut', 'dome nut'], 'square': ['square nut'], 't-nut': ['t nut', 'tee nut', 'tnut'], 'heat-set': ['heat set insert', 'threaded insert', 'brass insert', 'heat inserts'], 'coupling': ['coupling nut', 'long nut'], 'lock': ['lock nut', 'locknut'], 'jam': ['jam nut', 'thin nut'], 'castle': ['castle nut', 'slotted nut'], 'weld': ['weld nut']}

@family('nut', 'Nuts', 'Nut', params=dict(kind=choice('hex', NUTS)), tags=['nut', 'fastener', 'hardware'], aliases=['hex nut'])
def nut(kind='hex'):
    r = 44
    hole = 15
    if kind == 'hex':
        return hexagon(50, 50, r).difference(C(50, 50, hole))
    if kind == 'nyloc':
        return U(hexagon(50, 50, r).difference(C(50, 50, hole + 8)), ring(50, 50, hole + 8, hole))
    if kind == 'flange':
        return U(C(50, 50, 47).difference(C(50, 50, hole)), hexagon(50, 50, 33).difference(C(50, 50, hole))).difference(C(0, 0, 0))
    if kind == 'wing':
        w = lambda s: P((50 + s * 14, 40), (50 + s * 46, 74), (50 + s * 46, 90), (50 + s * 24, 80), (50 + s * 14, 62))
        body = U(hexagon(50, 40, 22), w(1), w(-1), R(34, 20, 66, 50))
        return body.difference(C(50, 40, 11))
    if kind == 'cap':
        return U(hexagon(50, 50, r).difference(ring(50, 50, 33, 24)))
    if kind == 'square':
        return R(10, 10, 90, 90).difference(C(50, 50, hole + 2))
    if kind == 't-nut':
        base = U(C(50, 50, 38), R(10, 42, 90, 58))
        g = U(C(50, 50, 40), *[P((50 + 36 * math.cos(a) - 4, 50 + 36 * math.sin(a)), (50 + 36 * math.cos(a) + 4, 50 + 36 * math.sin(a)), (50 + 47 * math.cos(a), 50 + 47 * math.sin(a))) for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)])
        g = U(C(50, 50, 40), R(8, 36, 24, 64), R(76, 36, 92, 64))
        return g.difference(C(50, 50, 16))
    if kind == 'heat-set':
        g = C(50, 50, 40)
        for i in range(16):
            a = 2 * math.pi * i / 16
            g = g.difference(C(50 + 41 * math.cos(a), 50 + 41 * math.sin(a), 4.5))
        return g.difference(C(50, 50, 16))
    if kind == 'coupling':
        return U(R(26, 4, 74, 96)).difference(R(42, 10, 58, 90))
    if kind == 'lock':
        return U(hexagon(50, 50, r).difference(star(50, 50, 30, 18, 8, 0.2)))
    if kind == 'jam':
        return U(R(8, 28, 92, 72)).difference(R(42, 34, 58, 66))
    if kind == 'castle':
        g = hexagon(50, 50, r).difference(C(50, 50, hole))
        for a in (0, 60, 120):
            g = g.difference(rot(R(50 - 52, 50 - 5, 50 + 52, 50 + 5), a))
        return hexagon(50, 50, r).difference(C(50, 50, hole)).difference(R(0, 45, 100, 55)).difference(R(45, 0, 55, 100))
    if kind == 'weld':
        g = U(R(14, 14, 86, 86), *[C(x, y, 7) for x, y in ((14, 14), (86, 14), (14, 86), (86, 86))])
        return g.difference(C(50, 50, 18))
    return hexagon(50, 50, r)

def _nut_variants():
    return [(k, NUT_NAMES[k], dict(kind=k)) for k in NUTS]
WASHERS = ['flat', 'fender', 'spring', 'split-lock', 'star', 'wave', 'o-ring', 'circlip', 'e-clip', 'retaining-ring', 'cotter-pin', 'spacer', 'standoff']
WASHER_NAMES = {'flat': 'Flat washer', 'fender': 'Fender washer', 'spring': 'Spring washer (side)', 'split-lock': 'Split lock washer', 'star': 'Star / tooth lock washer', 'wave': 'Wave washer', 'o-ring': 'O-ring', 'circlip': 'Circlip (external)', 'e-clip': 'E-clip', 'retaining-ring': 'Retaining ring', 'cotter-pin': 'Cotter pin', 'spacer': 'Spacer', 'standoff': 'Standoff'}
WASHER_ALIASES = {'flat': ['washer', 'flat washer'], 'fender': ['fender washer', 'penny washer'], 'spring': ['spring washer', 'belleville', 'disc spring'], 'split-lock': ['split lock washer', 'lock washer', 'helical'], 'star': ['star washer', 'tooth lock washer', 'serrated washer'], 'wave': ['wave washer', 'crescent'], 'o-ring': ['o ring', 'oring', 'seal'], 'circlip': ['circlip', 'snap ring', 'external circlip'], 'e-clip': ['e clip', 'eclip', 'e-ring'], 'retaining-ring': ['retaining ring', 'internal circlip'], 'cotter-pin': ['cotter pin', 'split pin', 'r-clip'], 'spacer': ['spacer', 'shim', 'bushing spacer'], 'standoff': ['standoff', 'stand-off', 'pcb standoff', 'hex standoff']}

@family('washer', 'Washers and rings', 'Washer / ring', params=dict(kind=choice('flat', WASHERS)), tags=['washer', 'ring', 'fastener'], aliases=['washer'])
def washer(kind='flat'):
    if kind == 'flat':
        return ring(50, 50, 44, 20)
    if kind == 'fender':
        return ring(50, 50, 48, 14)
    if kind == 'spring':
        return U(P((6, 36), (50, 26), (94, 36), (94, 52), (50, 42), (6, 52)))
    if kind == 'split-lock':
        g = ring(50, 50, 44, 22)
        return g.difference(rot(R(50, 46, 100, 54), 40))
    if kind == 'star':
        g = U(ring(50, 50, 36, 20))
        n = 12
        for i in range(n):
            a = 2 * math.pi * i / n
            g = U(g, P((50 + 33 * math.cos(a - 0.14), 50 + 33 * math.sin(a - 0.14)), (50 + 47 * math.cos(a), 50 + 47 * math.sin(a)), (50 + 33 * math.cos(a + 0.14), 50 + 33 * math.sin(a + 0.14))))
        return g
    if kind == 'wave':
        pts = [(6 + 88 * i / 40, 50 + 14 * math.sin(i / 40 * 4 * math.pi)) for i in range(41)]
        return line(pts, 14)
    if kind == 'o-ring':
        return ring(50, 50, 46, 31)
    if kind == 'circlip':
        g = ring(50, 50, 46, 26).difference(R(40, 78, 100, 100))
        g = g.difference(R(41, 70, 59, 100))
        return U(g, C(32, 74, 9), C(68, 74, 9)).difference(C(32, 74, 3)).difference(C(68, 74, 3))
    if kind == 'e-clip':
        g = C(50, 50, 46).difference(C(50, 50, 22)).difference(R(0, 0, 0, 0))
        g = C(50, 50, 46)
        g = g.difference(C(50, 50, 20)).difference(R(30, 70, 70, 100))
        for a in (0, 120, 240):
            pass
        g = C(50, 50, 46).difference(R(28, 54, 72, 100)).difference(C(50, 50, 19)).difference(C(50, 50, 0))
        g = ring(50, 50, 46, 14).difference(R(36, 56, 64, 100))
        g = g.difference(rot(R(46, 0, 54, 24), 0))
        return U(ring(50, 50, 46, 24).difference(R(38, 60, 62, 100)), *[C(50 + 24 * math.cos(a), 50 + 24 * math.sin(a), 8) for a in (math.pi * 0.0 - 0.0, math.pi, 1.5 * math.pi)])
    if kind == 'retaining-ring':
        g = ring(50, 50, 46, 30).difference(R(42, 76, 58, 100))
        return U(g, C(34, 78, 8), C(66, 78, 8)).difference(C(34, 78, 3)).difference(C(66, 78, 3))
    if kind == 'cotter-pin':
        loop = ring(50, 80, 22, 8)
        legs = U(R(34, 6, 46, 78), R(54, 6, 66, 78))
        return U(loop, legs)
    if kind == 'spacer':
        return R(30, 10, 70, 90).difference(R(44, 16, 56, 84))
    if kind == 'standoff':
        body = hexagon(50, 50, 0.1)
        return U(R(34, 22, 66, 78), R(42, 4, 58, 22), R(42, 78, 58, 96))
    return ring(50, 50, 44, 20)

def _washer_variants():
    return [(k, WASHER_NAMES[k], dict(kind=k)) for k in WASHERS]
