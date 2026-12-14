"""Turn the downloaded Google Fonts files into the static Bold files in fonts/.

Sources (github.com/google/fonts, OFL): overpassmono, barlowcondensed,
robotocondensed (variable, wght instanced to 700), atkinsonhyperlegible.
Usage: python scripts/prepare_fonts.py <download dir>
"""
import shutil
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

src = Path(sys.argv[1])
out = Path(__file__).resolve().parent.parent / "fonts"
out.mkdir(exist_ok=True)
for var, name in (("ofl_overpassmono_OverpassMono[wght].ttf", "OverpassMono-Bold.ttf"),
                  ("ofl_robotocondensed_RobotoCondensed[wght].ttf", "RobotoCondensed-Bold.ttf")):
    f = TTFont(src / var)
    inst = instancer.instantiateVariableFont(f, {"wght": 700})
    inst.save(out / name)
    print("instanced", name)
for fn in ("BarlowCondensed-Bold.ttf", "BarlowCondensed-SemiBold.ttf", "AtkinsonHyperlegible-Bold.ttf"):
    fam = fn.split("-")[0].lower()
    shutil.copy(src / f"ofl_{fam}_{fn}", out / fn)
for fam, nm in (("overpassmono", "OverpassMono"), ("barlowcondensed", "BarlowCondensed"),
                ("robotocondensed", "RobotoCondensed"), ("atkinsonhyperlegible", "AtkinsonHyperlegible")):
    shutil.copy(src / f"ofl_{fam}_OFL.txt", out / f"OFL-{nm}.txt")
