"""Label size presets and print limits.

M137 numbers are copied (not imported) from mech/systainer-m137/bins/params.py:
  LABEL_W / LABEL_T / LABEL_R / LABEL_LEN   lines 55-58
  LABEL_EAR_W / LABEL_EAR_L / LABEL_EAR_R   lines 71-73
  LABEL_HOLE_D / LABEL_HOLE_IN              lines 59-60
Gridfinity 1x/2x use the same plates (the holder's labels come from the
Label-Generator-Gridfinity format). Further widths extend at 42 mm per unit.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

# ---- 0.4 mm nozzle minimums (hard requirement of the brief) -------------------
NOZZLE = 0.4
MIN_STROKE = 0.8        # two lines
MIN_GAP = 0.6
MIN_CAP_HEIGHT = 3.0
MIN_ICON_FEATURE = 0.8
DEFAULT_LAYER = 0.2
DEFAULT_RECESS = 0.4
MAX_RECESS_FRAC = 0.6

# ---- copied from bins/params.py -------------------------------------------------
M137_W = 11.5           # params.py:55
M137_T = 0.8            # params.py:56
M137_R = 0.9            # params.py:57
M137_LEN = {1: 35.8, 2: 77.8}   # params.py:58
EAR_W = 5.7             # params.py:71
EAR_L = 1.0             # params.py:72
EAR_R = 0.2             # params.py:73
HOLE_D = 1.5            # params.py:59 (off by default, user decision 2026-11-08)
HOLE_IN = 0.5           # params.py:60
GRID_PITCH = 42.0       # Gridfinity unit
GRID_LEN = {n: round(35.8 + 42.0 * (n - 1), 1) for n in (1, 2, 3, 4)}
# 2 -> 77.8 matches M137_LEN[2]


@dataclass
class SizePreset:
    name: str
    width: float
    length: float          # along X
    thickness: float
    radius: float
    ears: bool
    source: str = ""

    def to_dict(self):
        return asdict(self)


def builtin_presets() -> dict[str, SizePreset]:
    """M137 1u/2u and Gridfinity 1x/2x (the widths in use, user answer 2026-11-08).
    Others are added by the user (user presets file, see model.load_user_presets)."""
    p = {}
    for n in (1, 2):
        p[f"M137 {n}u"] = SizePreset(f"M137 {n}u", M137_W, M137_LEN[n], M137_T, M137_R, True,
                                     "bins/params.py:55-58,71-73")
    for n in (1, 2):
        p[f"Gridfinity {n}x"] = SizePreset(f"Gridfinity {n}x", M137_W, GRID_LEN[n], M137_T,
                                           M137_R, True, "Label-Generator-Gridfinity format")
    return p


PRESETS = builtin_presets()
DEFAULT_PRESET = "M137 1u"
