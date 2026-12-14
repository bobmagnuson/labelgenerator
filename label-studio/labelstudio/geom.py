"""2-D helpers on shapely geometry (units: mm unless noted)."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import (MultiPolygon, Point, Polygon, box)
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union


def polys(g: BaseGeometry | None) -> list[Polygon]:
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if hasattr(g, "geoms"):
        out = []
        for h in g.geoms:
            out += polys(h)
        return out
    return []


def to_multi(g) -> MultiPolygon:
    return MultiPolygon(polys(g))


def union(gs) -> BaseGeometry:
    gs = [g for g in gs if g is not None and not g.is_empty]
    return unary_union(gs) if gs else Polygon()


def clean(g, min_area: float = 0.15, simplify: float = 0.01) -> BaseGeometry:
    """Repair, drop islands/holes smaller than min_area (mm^2), simplify curves."""
    if g is None or g.is_empty:
        return Polygon()
    g = g.buffer(0)
    out = []
    for p in polys(g):
        if p.area < min_area:
            continue
        holes = [h for h in p.interiors if Polygon(h).area >= min_area]
        out.append(Polygon(p.exterior, holes))
    g = unary_union(out) if out else Polygon()
    if simplify and not g.is_empty:
        g = g.simplify(simplify, preserve_topology=True)
    return g.buffer(0)


def rrect(w: float, h: float, r: float, cx: float = 0.0, cy: float = 0.0, res: int = 8) -> Polygon:
    r = max(0.0, min(r, w / 2, h / 2))
    b = box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r)
    return b.buffer(r, resolution=res) if r > 1e-9 else box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def circle(cx, cy, r, res=24) -> Polygon:
    return Point(cx, cy).buffer(r, resolution=res)


def regpoly(cx, cy, r, n, rot=0.0) -> Polygon:
    a = [rot + 2 * math.pi * i / n for i in range(n)]
    return Polygon([(cx + r * math.cos(t), cy + r * math.sin(t)) for t in a])


def star(cx, cy, r_out, r_in, n, rot=0.0) -> Polygon:
    pts = []
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        t = rot + math.pi * i / n
        pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return Polygon(pts)


def mirror_x(g):
    """Left-right mirror about x = 0 (reading view -> print view)."""
    return affinity.scale(g, xfact=-1, yfact=1, origin=(0, 0))


def fit_into(g, w, h, cx=0.0, cy=0.0, keep_aspect=True, scale_cap=None):
    """Scale and centre g inside a w x h box centred at (cx, cy)."""
    if g.is_empty:
        return g
    x0, y0, x1, y1 = g.bounds
    gw, gh = max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)
    k = min(w / gw, h / gh)
    if scale_cap:
        k = min(k, scale_cap)
    g = affinity.scale(g, k, k, origin=(0, 0))
    x0, y0, x1, y1 = g.bounds
    return affinity.translate(g, cx - (x0 + x1) / 2, cy - (y0 + y1) / 2)


def thicken(g, amount: float):
    """Offset outline outward (the 'thicken strokes' tool)."""
    return g.buffer(amount, join_style=1, resolution=8) if amount else g


def triangulate_xy(p: Polygon):
    """Return (vertices Nx2, faces Mx3) for a polygon with holes."""
    import trimesh
    v, f = trimesh.creation.triangulate_polygon(p, engine="earcut")
    return np.asarray(v), np.asarray(f)
