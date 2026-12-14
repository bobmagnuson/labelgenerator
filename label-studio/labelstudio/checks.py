"""0.4 mm nozzle minimum-feature checks on 2-D geometry."""
from __future__ import annotations

from dataclasses import dataclass

from shapely.geometry.base import BaseGeometry

from . import presets as PR
from .geom import polys

MITRE = dict(join_style=2, mitre_limit=5.0)


@dataclass
class Issue:
    kind: str          # stroke | gap | cap | feature | fit | edge | overflow
    message: str
    x: float = 0.0
    y: float = 0.0
    severity: str = "warn"      # warn | error
    fix: str = ""               # thicken | condensed | ""


def thin_regions(g: BaseGeometry, min_w: float, min_area: float = 0.07):
    """Parts of g narrower than min_w (morphological opening, mitre corners)."""
    if g.is_empty:
        return []
    r = min_w / 2 - 0.005
    opened = g.buffer(-r, **MITRE).buffer(r, **MITRE)
    return [p for p in polys(g.difference(opened).buffer(0)) if p.area >= min_area]


def narrow_gaps(g: BaseGeometry, min_gap: float, min_area: float = 0.07):
    """Gaps in g narrower than min_gap (morphological closing)."""
    if g.is_empty:
        return []
    r = min_gap / 2 - 0.005
    closed = g.buffer(r, **MITRE).buffer(-r, **MITRE)
    return [p for p in polys(closed.difference(g).buffer(0)) if p.area >= min_area]


def merge_near(issues: list, dist: float = 2.0) -> list:
    kept: list = []
    for i in issues:
        if not any(k.kind == i.kind and abs(k.x - i.x) < dist and abs(k.y - i.y) < dist for k in kept):
            kept.append(i)
    return kept


def check_content(g: BaseGeometry, min_stroke=PR.MIN_STROKE, min_gap=PR.MIN_GAP,
                  what="content") -> list:
    out = []
    for p in thin_regions(g, min_stroke):
        c = p.representative_point()
        out.append(Issue("stroke", f"{what}: stroke thinner than {min_stroke} mm", c.x, c.y,
                         fix="thicken"))
    for p in narrow_gaps(g, min_gap):
        c = p.representative_point()
        out.append(Issue("gap", f"{what}: gap narrower than {min_gap} mm", c.x, c.y))
    return merge_near(out)


def icon_feature_ok(g: BaseGeometry, min_w=PR.MIN_ICON_FEATURE, frac=0.03):
    """(ok, fraction): ok if under `frac` of the icon's area is thinner than min_w."""
    if g.is_empty:
        return True, 0.0
    thin = sum(p.area for p in thin_regions(g, min_w, 0.0))
    return thin / g.area < frac, thin / g.area


def stroke_width_estimate(g: BaseGeometry) -> float:
    """Area / half-perimeter: approximates the dominant stroke width of bold text."""
    return 2 * g.area / g.length if g.length else 0.0
