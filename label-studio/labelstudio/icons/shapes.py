"""Primitives for the parametric icon generators. Unit square 0..100, y up."""
from __future__ import annotations

import math

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..geom import circle, regpoly, star, rrect


def R(x0, y0, x1, y1):
    return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def RR(cx, cy, w, h, r=3):
    return rrect(w, h, r, cx, cy, res=6)


def C(cx, cy, r):
    return circle(cx, cy, r, res=16)


def P(*pts):
    return Polygon(pts)


def U(*gs):
    return unary_union([g for g in gs if g is not None and not g.is_empty])


def ring(cx, cy, ro, ri):
    return C(cx, cy, ro).difference(C(cx, cy, ri))


def hexagon(cx, cy, r, rot=math.pi / 6):
    return regpoly(cx, cy, r, 6, rot)


def line(pts, w):
    return LineString(pts).buffer(w / 2, cap_style=1, join_style=1, resolution=4)


def rot(g, deg, cx=50, cy=50):
    return affinity.rotate(g, deg, origin=(cx, cy))


def move(g, dx, dy):
    return affinity.translate(g, dx, dy)


def mirror_y(g, cy=50):
    return affinity.scale(g, 1, -1, origin=(0, cy))


def zigzag(x0, x1, y, amp, pitch, w):
    pts = []
    x = x0
    i = 0
    while x <= x1:
        pts.append((x, y + (amp if i % 2 else -amp)))
        x += pitch / 2
        i += 1
    return line(pts, w)


def coil(x0, x1, cy, amp, turns, w):
    pts = []
    n = turns * 12
    for i in range(n + 1):
        t = i / n
        pts.append((x0 + (x1 - x0) * t + 0, cy + amp * math.sin(t * turns * 2 * math.pi)))
    return line(pts, w)


def normalise(g, margin=2.0):
    """Centre g in the unit square, scale to fit within 100 - 2 margin."""
    if g.is_empty:
        return g
    x0, y0, x1, y1 = g.bounds
    k = (100 - 2 * margin) / max(x1 - x0, y1 - y0, 1e-9)
    g = affinity.scale(g, k, k, origin=(0, 0))
    x0, y0, x1, y1 = g.bounds
    return affinity.translate(g, 50 - (x0 + x1) / 2, 50 - (y0 + y1) / 2)
