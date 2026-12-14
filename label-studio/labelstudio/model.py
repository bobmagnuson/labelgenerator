"""Batch / Label data model and project JSON."""
from __future__ import annotations

import copy
import csv
import json
import os
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import presets as PR

STYLES = {
    "filled": "Recessed, filled (flush, colour change in first layers)",
    "open": "Recessed, open (true engraving)",
    "raised": "Raised (option; prints on the content)",
}
LAYOUTS = {
    "icon-left": "Icon left, text right",
    "icon-right": "Icon right, text left",
    "icon-both": "Icon at both ends",
    "icon-only": "Icon only",
    "text-only": "Text only",
}


def appdata_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "LabelStudio"


@dataclass
class IconRef:
    id: str = ""                    # library id or "user:<name>"
    params: dict = field(default_factory=dict)
    scale: float = 1.0
    dx: float = 0.0
    dy: float = 0.0
    flip: bool = False

    @staticmethod
    def from_dict(d):
        if not d:
            return None
        names = {f.name for f in fields(IconRef)}
        return IconRef(**{k: d[k] for k in d if k in names})


@dataclass
class Label:
    preset: str = PR.DEFAULT_PRESET
    width: float = PR.M137_W
    length: float = PR.M137_LEN[1]
    thickness: float = PR.M137_T
    radius: float = PR.M137_R
    ears: bool = True
    holes: bool = False
    line1: str = ""
    line2: str = ""
    measurement: str = ""
    icon: IconRef | None = None
    layout: str = "icon-left"
    style: str | None = None            # None -> batch default
    font: str | None = None
    recess_depth: float | None = None   # None -> batch default
    thicken: float = 0.0                # outward offset of content, mm
    text_align: str = "left"
    cap_height: float | None = None     # override line-1 cap height
    name: str = ""

    def title(self) -> str:
        t = " ".join(x for x in (self.line1, self.measurement, self.line2) if x)
        return t or (self.icon.id if self.icon else "(blank)")

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d):
        d = dict(d)
        ic = IconRef.from_dict(d.pop("icon", None))
        names = {f.name for f in fields(Label)}
        lab = Label(**{k: v for k, v in d.items() if k in names})
        lab.icon = ic
        return lab

    def apply_preset(self, name, presets=None):
        presets = presets or all_presets()
        p = presets[name]
        self.preset = name
        self.width, self.length, self.thickness = p.width, p.length, p.thickness
        self.radius, self.ears = p.radius, p.ears


@dataclass
class Batch:
    name: str = "Untitled batch"
    style: str = "filled"
    recess_depth: float = PR.DEFAULT_RECESS
    layer_height: float = PR.DEFAULT_LAYER
    font: str = "roboto-condensed"
    base_color: str = "#151515"
    content_color: str = "#F2F2F2"
    bed_w: float = 256.0
    bed_h: float = 256.0
    spacing: float = 3.0
    labels: list = field(default_factory=list)

    def to_dict(self):
        d = asdict(self)
        d["labels"] = [lab.to_dict() for lab in self.labels]
        d["format"] = 1
        return d

    @staticmethod
    def from_dict(d):
        d = dict(d)
        d.pop("format", None)
        labels = [Label.from_dict(x) for x in d.pop("labels", [])]
        names = {f.name for f in fields(Batch)}
        b = Batch(**{k: v for k, v in d.items() if k in names})
        b.labels = labels
        return b

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_dict(), indent=1), encoding="utf8")

    @staticmethod
    def load(path):
        return Batch.from_dict(json.loads(Path(path).read_text(encoding="utf8")))

    # effective per-label settings
    def style_of(self, lab: Label) -> str:
        return lab.style or self.style

    def font_of(self, lab: Label) -> str:
        return lab.font or self.font

    def depth_of(self, lab: Label) -> float:
        d = lab.recess_depth if lab.recess_depth is not None else self.recess_depth
        return snap_depth(d, self.layer_height, lab.thickness)


def snap_depth(d: float, layer: float, thickness: float) -> float:
    """Snap to the layer height, at least one layer, at most 60 % of the plate."""
    layer = max(layer, 0.05)
    lim = int((PR.MAX_RECESS_FRAC * thickness + 1e-9) // layer)
    n = max(1, min(round(d / layer), max(lim, 1)))
    return round(n * layer, 4)


# ---- presets (builtin + user) -------------------------------------------------
def user_presets_path() -> Path:
    return appdata_dir() / "presets.json"


def all_presets() -> dict:
    p = dict(PR.PRESETS)
    f = user_presets_path()
    try:
        if f.exists():
            for k, v in json.loads(f.read_text(encoding="utf8")).items():
                p[k] = PR.SizePreset(**v)
    except Exception:
        pass
    return p


def save_user_preset(preset: PR.SizePreset):
    f = user_presets_path()
    f.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}
    cur[preset.name] = preset.to_dict()
    f.write_text(json.dumps(cur, indent=1), encoding="utf8")


# ---- batch tools ----------------------------------------------------------------
_NUM = re.compile(r"(\d+(?:\.\d+)?)(?!.*\d)")
LADDER = [4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100]


def next_size(measure: str, step: float | None = None) -> str:
    """'M3 x 8' -> 'M3 x 10' (metric length ladder); with step, add it instead."""
    m = _NUM.search(measure)
    if not m:
        return measure
    v = float(m.group(1))
    nv = v + step if step is not None else next((x for x in LADDER if x > v + 1e-9), v + 10)
    s = str(int(nv)) if float(nv).is_integer() else f"{nv:g}"
    return measure[:m.start(1)] + s + measure[m.end(1):]


def duplicate_next(lab: Label) -> Label:
    n = copy.deepcopy(lab)
    if lab.measurement:
        n.measurement = next_size(lab.measurement)
    return n


CSV_COLUMNS = ("line1", "line2", "measurement", "icon", "size")


def import_csv(path, batch: Batch, icon_lookup=None) -> list:
    out = []
    pres = all_presets()
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            lab = Label(line1=row.get("line1", ""), line2=row.get("line2", ""),
                        measurement=row.get("measurement", ""))
            size = row.get("size", "")
            if size:
                norm = size.lower().replace(" ", "")
                key = next((k for k in pres if k.lower().replace(" ", "") == norm), None)
                digits = norm.rstrip("ux")
                if key is None and digits.isdigit() and f"M137 {digits}u" in pres:
                    key = f"M137 {digits}u"
                if key is None:
                    raise ValueError(f"unknown size '{size}' (known: {', '.join(pres)})")
                lab.apply_preset(key, pres)
            ic = row.get("icon", "")
            if ic:
                ref = icon_lookup(ic) if icon_lookup else IconRef(ic)
                if ref is None:
                    raise ValueError(f"unknown icon '{ic}'")
                lab.icon = ref
            out.append(lab)
    batch.labels += out
    return out
