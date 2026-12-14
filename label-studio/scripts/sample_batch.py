"""Build and export a sample batch (a dozen labels, one per icon family) for a test print.

    python scripts/sample_batch.py [outdir]      # default: export/sample
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from labelstudio.export import export_batch  # noqa: E402
from labelstudio.icons.library import get_library  # noqa: E402
from labelstudio.model import Batch, IconRef, Label  # noqa: E402

SAMPLES = [
    # (line1, line2, measurement, icon id, preset, layout, style)
    ("Pan head", "", "M3 x 10", "screw:pan-phillips-medium", "M137 1u", "icon-left", None),
    ("Socket cap", "", "M4 x 16", "screw:socket-cap-allen-long", "M137 1u", "icon-left", None),
    ("Hex nut", "", "M5", "nut:hex", "M137 1u", "icon-left", None),
    ("Flat washer", "", "M3", "washer:flat", "M137 1u", "icon-left", None),
    ("Flange coupler", "", "5 mm", "motion:flange-coupler", "M137 1u", "icon-left", None),
    ("Ball bearing", "608ZZ", "", "motion:ball-bearing", "M137 2u", "icon-left", None),
    ("Ring lugs", "Assorted", "M4", "wiring:ring-terminal", "M137 1u", "icon-left", "open"),
    ("JST XH", "2.5 mm pitch", "", "wiring:jst-xh-3", "M137 2u", "icon-right", None),
    ("Resistors", "1/4 W", "", "electronics:resistor", "M137 1u", "icon-left", None),
    ("Servo", "", "SG90", "electronics:servo", "M137 1u", "icon-left", None),
    ("Heat-set inserts", "Brass", "M3 x 5.7", "nut:heat-set", "M137 2u", "icon-both", None),
    ("", "", "", "general:wrench", "M137 1u", "icon-only", None),
    ("Hex keys", "Metric set", "", "", "M137 2u", "text-only", "raised"),
]


def build() -> Batch:
    lib = get_library()
    b = Batch(name="sample-batch")
    for l1, l2, me, ic, pre, lay, st in SAMPLES:
        lab = Label(line1=l1, line2=l2, measurement=me, layout=lay, style=st)
        lab.apply_preset(pre)
        if l1 == "Flange coupler":
            lab.font = "barlow-condensed"     # does not fit in the default font at 3 mm caps
        if ic:
            e = lib.get(ic)
            lab.icon = IconRef(e.id, dict(e.params))
        b.labels.append(lab)
    return b


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "export" / "sample"
    b = build()
    b.save(out.parent / "sample-batch.json") if out.parent.exists() else None
    r = export_batch(b, out)
    print("\n".join(r["log"]))
    for f in r["files"]:
        print(f)
    for it in r["items"]:
        for i in it.comp.issues:
            print("WARN", it.name, i.kind, i.message)
