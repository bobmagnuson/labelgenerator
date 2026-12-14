"""Text -> shapely outlines, from the bundled static OFL fonts in fonts/.

No kerning (GPOS) is applied; advances only. Curves are flattened at FLAT mm
tolerance relative to em before scaling.
"""
from __future__ import annotations

import functools
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

from .geom import polys

FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"

# id -> (file, display name)
FONTS = {
    "roboto-condensed": ("RobotoCondensed-Bold.ttf", "Roboto Condensed Bold"),
    "barlow-condensed": ("BarlowCondensed-Bold.ttf", "Barlow Condensed Bold"),
    "barlow-condensed-semi": ("BarlowCondensed-SemiBold.ttf", "Barlow Condensed SemiBold"),
    "overpass-mono": ("OverpassMono-Bold.ttf", "Overpass Mono Bold"),
    "atkinson": ("AtkinsonHyperlegible-Bold.ttf", "Atkinson Hyperlegible Bold"),
}
DEFAULT_FONT = "roboto-condensed"     # see fonts/CHOICE.md
CONDENSED_FONT = "barlow-condensed"


class _FlatPen(BasePen):
    def __init__(self, gs, steps=8):
        super().__init__(gs)
        self.contours: list[list[tuple[float, float]]] = []
        self.cur: list[tuple[float, float]] = []
        self.steps = steps

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, a, b, c):
        p0 = self.cur[-1]
        n = self.steps
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append((u**3 * p0[0] + 3 * u * u * t * a[0] + 3 * u * t * t * b[0] + t**3 * c[0],
                             u**3 * p0[1] + 3 * u * u * t * a[1] + 3 * u * t * t * b[1] + t**3 * c[1]))

    def _qCurveToOne(self, a, b):
        p0 = self.cur[-1]
        n = self.steps
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append((u * u * p0[0] + 2 * u * t * a[0] + t * t * b[0],
                             u * u * p0[1] + 2 * u * t * a[1] + t * t * b[1]))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


def _contours_to_geom(contours):
    """Nonzero fill via orientation: the biggest contour sets the 'outer' sign."""
    ps = []
    for c in contours:
        pg = Polygon(c)
        if not pg.is_valid:
            pg = pg.buffer(0)
        if pg.is_empty:
            continue
        a = Polygon(c).area
        sa = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1])) / 2
        ps.append((sa, pg))
    if not ps:
        return Polygon()
    ref = max(ps, key=lambda t: abs(t[0]))[0] > 0
    outer = unary_union([p for s, p in ps if (s > 0) == ref])
    inner = [p for s, p in ps if (s > 0) != ref]
    return outer.difference(unary_union(inner)) if inner else outer


class Font:
    def __init__(self, path: Path):
        self.tt = TTFont(str(path))
        self.gs = self.tt.getGlyphSet()
        self.cmap = self.tt.getBestCmap()
        self.upm = self.tt["head"].unitsPerEm
        os2 = self.tt["OS/2"]
        self.cap = getattr(os2, "sCapHeight", 0) or int(0.7 * self.upm)
        self.xh = getattr(os2, "sxHeight", 0) or int(0.5 * self.upm)
        self.hmtx = self.tt["hmtx"]
        self._cache: dict[str, tuple[object, float]] = {}

    def glyph(self, ch: str):
        if ch in self._cache:
            return self._cache[ch]
        name = self.cmap.get(ord(ch)) or self.cmap.get(0xFFFD) or ".notdef"
        pen = _FlatPen(self.gs)
        self.gs[name].draw(pen)
        g = _contours_to_geom(pen.contours)
        adv = self.hmtx[name][0]
        self._cache[ch] = (g, adv)
        return self._cache[ch]

    def text_geom(self, s: str, cap_height_mm: float, tracking: float = 0.0):
        """Outline of s with baseline at y=0, x from 0; scaled so cap height = cap_height_mm.
        Returns (geom, advance_width_mm)."""
        k = cap_height_mm / self.cap
        x = 0.0
        parts = []
        for ch in s:
            g, adv = self.glyph(ch)
            if not g.is_empty and ch != " ":
                parts.append(affinity.translate(g, x, 0))
            x += adv + tracking * self.upm
        geom = unary_union(parts) if parts else Polygon()
        return affinity.scale(geom, k, k, origin=(0, 0)), x * k


@functools.lru_cache(maxsize=None)
def get_font(font_id: str) -> Font:
    fn = FONTS[font_id][0]
    return Font(FONT_DIR / fn)


def available() -> list[str]:
    return [k for k, (fn, _) in FONTS.items() if (FONT_DIR / fn).exists()]
