"""SVG import: sanitise, flatten to filled shapes, strokes to outlines, validate."""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET

from shapely import affinity
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .. import checks
from .. import presets as PR
from ..geom import clean, polys
from .shapes import normalise

MAX_BYTES = 300_000
MAX_NODES = 2000
ALLOWED_TAGS = {"svg", "g", "path", "rect", "circle", "ellipse", "polygon", "polyline", "line",
                "title", "desc", "defs"}
BAD_ATTR = re.compile(r"^(on\w+|href|xlink:href|style)$", re.I)
URL_RE = re.compile(r"url\s*\(|javascript:|data:|@import", re.I)


class SvgError(ValueError):
    pass


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def sanitise_svg(text: str) -> str:
    """Return a cleaned SVG string, or raise SvgError. No scripts, no external refs."""
    if len(text.encode("utf8", "ignore")) > MAX_BYTES:
        raise SvgError(f"SVG larger than {MAX_BYTES} bytes")
    if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
        raise SvgError("DOCTYPE / ENTITY declarations are not allowed")
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, RecursionError) as e:
        raise SvgError(f"not valid SVG/XML: {e}")
    if _local(root.tag) != "svg":
        raise SvgError("root element is not <svg>")
    n = 0
    stack = [(root, 0)]
    while stack:                     # iterative: hostile nesting must not blow the Python stack
        el, depth = stack.pop()
        n += 1
        if n > MAX_NODES:
            raise SvgError("too many elements")
        if depth > 40:
            raise SvgError("elements nested too deeply")
        tag = _local(el.tag)
        if tag not in ALLOWED_TAGS:
            raise SvgError(f"element <{tag}> is not allowed")
        for k in list(el.attrib):
            kl = _local(k)
            v = el.attrib[k]
            if BAD_ATTR.match(kl) and kl != "style":
                raise SvgError(f"attribute {kl} is not allowed")
            if URL_RE.search(v):
                raise SvgError(f"attribute {kl} references something external or scripted")
        stack += [(c, depth + 1) for c in el]
    return ET.tostring(root, encoding="unicode")


def _style(el) -> dict:
    d = {}
    for part in (el.attrib.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    for k in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-rule"):
        if k in el.attrib:
            d.setdefault(k, el.attrib[k])
    return d


def svg_to_geom(text: str) -> BaseGeometry:
    """Flatten a (sanitised) SVG to filled polygons. Y flipped to y-up, raw units."""
    import svgelements as se
    text = sanitise_svg(text)
    svg = se.SVG.parse(io.StringIO(text), reify=True, ppi=96)
    parts = []
    for el in svg.elements():
        if isinstance(el, (se.Group, se.SVG)):
            continue
        if not isinstance(el, se.Shape):
            continue
        try:
            path = se.Path(el) if not isinstance(el, se.Path) else el
            path.reify()
        except Exception:
            continue
        fill = el.fill.hex if (el.fill is not None and el.fill.value is not None) else None
        has_fill = el.fill is None or el.fill.value is not None
        stroke_w = float(el.stroke_width or 0)
        has_stroke = el.stroke is not None and el.stroke.value is not None and stroke_w > 0
        subs = []
        for sub in path.as_subpaths():
            sp = se.Path(sub)
            pts = [(float(q[0]), float(q[1])) for q in sp.npoint(__import__("numpy").linspace(0, 1, max(8, min(200, int(sp.length(error=1e-3) / 1.0) + 8))))]
            if len(pts) >= 2:
                subs.append(pts)
        polys_f = []
        for pts in subs:
            closed = len(pts) > 3 and (pts[0] == pts[-1] or (abs(pts[0][0] - pts[-1][0]) + abs(pts[0][1] - pts[-1][1])) < 1e-6
                                       or isinstance(el, (se.Polygon, se.Rect, se.Circle, se.Ellipse)) or str(path).strip().lower().endswith("z"))
            if has_fill and len(pts) >= 3:
                pg = Polygon(pts).buffer(0)
                polys_f.append(pg)
            if has_stroke:
                ls = LineString(pts)
                parts.append(ls.buffer(stroke_w / 2, cap_style=1, join_style=1, resolution=4))
        if polys_f:
            # even-odd-ish: first polygon outer, later subpaths cut holes when contained
            polys_f.sort(key=lambda p: -p.area)
            acc = None
            for p in polys_f:
                if acc is None:
                    acc = p
                elif acc.contains(p.representative_point()):
                    acc = acc.difference(p)
                else:
                    acc = acc.union(p)
            parts.append(acc)
    g = unary_union(parts) if parts else Polygon()
    if g.is_empty:
        raise SvgError("no filled or stroked shapes found")
    return affinity.scale(g, 1, -1, origin=(0, 0))


def import_svg(text: str, margin: float = 2.0, min_w: float = PR.MIN_ICON_FEATURE, box_mm: float = 8.5):
    """Sanitise + flatten + normalise to the 0..100 box. Returns (geom, report dict)."""
    g = svg_to_geom(text)
    g = clean(normalise(g, margin), min_area=0.5, simplify=0.15)
    return g, validate_icon(g, min_w, box_mm)


def validate_icon(g: BaseGeometry, min_w: float = PR.MIN_ICON_FEATURE, box_mm: float = 8.5) -> dict:
    """Check the minimum feature size when the icon is printed `box_mm` high."""
    k = box_mm / 100.0
    gm = affinity.scale(g, k, k, origin=(0, 0))
    ok, frac = checks.icon_feature_ok(gm, min_w)
    gaps = checks.narrow_gaps(gm, PR.MIN_GAP)
    return dict(ok=ok and len(gaps) == 0, thin_fraction=frac, narrow_gaps=len(gaps),
                valid=gm.is_valid, parts=len(polys(g)),
                message=("passes minimum features" if ok and not gaps else
                         f"{frac * 100:.1f}% of the area is thinner than {min_w} mm; {len(gaps)} gap(s) under {PR.MIN_GAP} mm"))


def geom_to_svg_path(g: BaseGeometry, precision: int = 2) -> str:
    """Even-odd path data in the 0..100 box, y down (SVG convention)."""
    out = []
    for p in polys(g):
        for ring in [p.exterior, *p.interiors]:
            pts = [(round(x, precision), round(100 - y, precision)) for x, y in ring.coords[:-1]]
            out.append("M" + " L".join(f"{x:g},{y:g}" for x, y in pts) + " Z")
    return " ".join(out)


def geom_to_svg(g: BaseGeometry, title: str = "") -> str:
    t = f"<title>{ET.Element('x').tag and title.replace('<', '').replace('&', '')}</title>" if title else ""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">' + t +
            f'<path fill="#000" fill-rule="evenodd" d="{geom_to_svg_path(g)}"/></svg>')
