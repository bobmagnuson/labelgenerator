"""Render a contact sheet of the built-in icons to a PNG (for eyeballing).

    python scripts/icon_sheet.py out.png [category-substring] [columns]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from labelstudio.geom import polys  # noqa: E402
from labelstudio.icons.library import FAMILIES, build_catalog  # noqa: E402

out = sys.argv[1]
flt = sys.argv[2].lower() if len(sys.argv) > 2 else ""
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 14
cat = [e for e in build_catalog() if flt in (e.category + e.id).lower()]
S = 96
rows = (len(cat) + cols - 1) // cols
im = Image.new("RGB", (cols * S, rows * S), "white")
d = ImageDraw.Draw(im)
for i, e in enumerate(cat):
    g = FAMILIES[e.family].build(**e.params)
    ox, oy = (i % cols) * S + 4, (i // cols) * S + 4
    k = (S - 8) / 100
    for p in polys(g):
        d.polygon([(ox + x * k, oy + (100 - y) * k) for x, y in p.exterior.coords], fill="black")
        for h in p.interiors:
            d.polygon([(ox + x * k, oy + (100 - y) * k) for x, y in h.coords], fill="white")
    d.rectangle([ox - 4, oy - 4, ox - 4 + S, oy - 4 + S], outline=(210, 210, 210))
    d.text((ox - 2, oy - 3), str(i), fill=(200, 0, 0))
im.save(out)
print(len(cat), "icons ->", out)
