"""Measure the candidate fonts at 3, 4 and 5 mm cap height against the 0.4 mm nozzle minimums.

    python scripts/font_test.py            # prints the table and writes fonts/CHOICE.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shapely.ops import polylabel  # noqa: E402

from labelstudio import checks  # noqa: E402
from labelstudio.fonts import FONTS, get_font  # noqa: E402
from labelstudio.geom import polys  # noqa: E402

SAMPLE = "M3 x 10 Hex nut 608ZZ Flange coupler"
CAPS = (3.0, 4.0, 5.0)


def counter(font, cap):
    d = []
    for ch in "e8a":
        g, _ = font.text_geom(ch, cap)
        for p in polys(g):
            for h in p.interiors:
                from shapely.geometry import Polygon
                hp = Polygon(h)
                pt = polylabel(hp, 0.005)
                d.append(2 * hp.exterior.distance(pt))
    return min(d) if d else 0.0


rows = []
for fid, (fn, name) in FONTS.items():
    f = get_font(fid)
    for cap in CAPS:
        stem = f.text_geom("I", cap)[0].bounds
        stem = stem[2] - stem[0]
        bar = f.text_geom("-", cap)[0].bounds
        bar = bar[3] - bar[1]
        g, w = f.text_geom(SAMPLE, cap)
        thin = len(checks.thin_regions(g, 0.8))
        gaps = len(checks.narrow_gaps(g, 0.6))
        rows.append((name, cap, stem, bar, counter(f, cap), w, thin, gaps))

hdr = "| Font | Cap mm | Stem I | Bar - | Min counter | Sample width mm | Thin spots <0.8 | Gaps <0.6 |\n|---|---|---|---|---|---|---|---|\n"
body = "".join(f"| {n} | {c:g} | {s:.2f} | {b:.2f} | {k:.2f} | {w:.1f} | {t} | {g} |\n" for n, c, s, b, k, w, t, g in rows)
print(hdr + body)
(Path(__file__).resolve().parent.parent / "fonts" / "CHOICE_table.md").write_text(hdr + body, encoding="utf8")
