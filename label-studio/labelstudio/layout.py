"""Compose a label: plate outline, content in reading view, print-view mirror, issues."""
from __future__ import annotations

from dataclasses import dataclass, field

from shapely import affinity
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from . import checks
from . import presets as PR
from .fonts import CONDENSED_FONT, DEFAULT_FONT, available, get_font
from .geom import clean, fit_into, mirror_x, rrect, thicken, union
from .model import Batch, Label

EDGE_Y = 1.2          # margin from the long edges to content
EDGE_X = 1.5          # margin from the short ends (more with holes)
ICON_MM = 8.5         # default icon box height (bins/labels.py ICON_H)
ICON_GAP = 1.2
CAPS_ONE = 5.5
CAPS_TWO = (4.2, 3.0)
LINE_GAP = 1.2


@dataclass
class Composed:
    label: Label
    plate: BaseGeometry                 # outline incl. ears, reading view (symmetric)
    body: BaseGeometry                  # outline without ears
    content: BaseGeometry               # reading view, y up
    issues: list = field(default_factory=list)
    text_lines: list = field(default_factory=list)
    style: str = "filled"
    depth: float = 0.4
    font: str = DEFAULT_FONT

    @property
    def content_print(self):
        """Model/print view: mirrored left-right (label prints face down)."""
        return mirror_x(self.content)

    @property
    def plate_print(self):
        return mirror_x(self.plate)


def plate_outline(lab: Label):
    body = rrect(lab.length, lab.width, lab.radius)
    plate = body
    if lab.ears:
        plate = body.union(rrect(lab.length + 2 * PR.EAR_L, PR.EAR_W, PR.EAR_R))
    if lab.holes:
        from .geom import circle
        for s in (-1, 1):
            plate = plate.difference(circle(s * (lab.length / 2 - PR.HOLE_IN), 0, PR.HOLE_D / 2))
    return plate, body


def _text_lines(lab: Label):
    first = lab.line1.strip()
    second = " ".join(x for x in (lab.measurement.strip(), lab.line2.strip()) if x)
    if first and second:
        return [first, second]
    return [first or second] if (first or second) else []


def _place_text(lines, font_id, x0, x1, avail_h, cap1, align, issues):
    """Return union geometry of lines in box [x0,x1] x centred vertically, plus info."""
    if not lines:
        return None, []
    font = get_font(font_id)
    n = len(lines)
    if cap1:
        caps = [cap1] if n == 1 else [cap1, max(PR.MIN_CAP_HEIGHT, cap1 * 0.72)]
    else:
        caps = [CAPS_ONE] if n == 1 else list(CAPS_TWO)
    width = x1 - x0
    # shrink the whole block uniformly until the widest line fits, down to the minimum cap height
    def widths(cs):
        return [font.text_geom(t, c)[1] for t, c in zip(lines, cs)]
    ws = widths(caps)
    shrunk = False
    for idx, (c, w) in enumerate(zip(caps, ws)):
        if w > width:
            nc = max(PR.MIN_CAP_HEIGHT, c * width / w)
            shrunk = shrunk or nc < c
            caps[idx] = nc
    ws = widths(caps)
    squeeze = 1.0
    if max(ws) > width + 1e-6:
        squeeze = width / max(ws)
        issues.append(checks.Issue(
            "overflow", f"Text does not fit at the {PR.MIN_CAP_HEIGHT} mm minimum; squeezed to {squeeze * 100:.0f}% width "
            "(strokes get thinner). Use the condensed font or shorter text.", severity="error", fix="condensed"))
    elif shrunk and min(caps) < PR.MIN_CAP_HEIGHT + 1e-6:
        issues.append(checks.Issue("cap", f"Text is at the minimum cap height ({PR.MIN_CAP_HEIGHT} mm); "
                                   "a condensed font or shorter text gives more room.", fix="condensed"))
    total = sum(caps) + LINE_GAP * (n - 1)
    if total > avail_h + 1e-6:
        issues.append(checks.Issue("overflow", "Text lines are taller than the label.", severity="error"))
    ytop = total / 2
    parts, info = [], []
    for t, c in zip(lines, caps):
        g, adv = font.text_geom(t, c)
        w = adv * squeeze
        if squeeze != 1.0:
            g = affinity.scale(g, squeeze, 1, origin=(0, 0))
        base_y = ytop - c
        if align == "center":
            dx = x0 + (width - w) / 2
        elif align == "right":
            dx = x1 - w
        else:
            dx = x0
        g = affinity.translate(g, dx, base_y)
        parts.append(g)
        info.append(dict(text=t, cap=round(c, 2), x=dx, width=w))
        if c < PR.MIN_CAP_HEIGHT - 1e-6:
            issues.append(checks.Issue("cap", f"Cap height {c:.2f} mm is under {PR.MIN_CAP_HEIGHT} mm.", severity="error"))
        ytop = base_y - LINE_GAP
    return union(parts), info


def compose(lab: Label, batch: Batch, library=None) -> Composed:
    issues: list = []
    plate, body = plate_outline(lab)
    font_id = batch.font_of(lab)
    if font_id not in available():
        font_id = DEFAULT_FONT
    ex = EDGE_X + (PR.HOLE_IN + PR.HOLE_D / 2 if lab.holes else 0)
    x0, x1 = -lab.length / 2 + ex, lab.length / 2 - ex
    avail_h = lab.width - 2 * EDGE_Y
    icon_h = min(ICON_MM, avail_h)
    lines = _text_lines(lab)
    layout = lab.layout
    has_icon = bool(lab.icon and lab.icon.id)
    if layout == "text-only" or not has_icon and layout != "icon-only":
        layout_eff = "text-only"
    else:
        layout_eff = layout
    if not lines and layout_eff != "icon-only":
        layout_eff = "icon-only" if has_icon else "text-only"
    icon_geoms = []

    def icon_at(cx, size):
        from .icons.library import get_library
        g = (library or get_library()).geometry(lab.icon)
        if g is None:
            return None
        s = min(size * lab.icon.scale, lab.width - 2 * 0.6)
        g = fit_into(g, s, s, 0, 0)
        return affinity.translate(g, cx + lab.icon.dx, lab.icon.dy)

    text_x0, text_x1, align = x0, x1, lab.text_align
    if layout_eff == "icon-left" and has_icon:
        g = icon_at(x0 + icon_h / 2, icon_h)
        icon_geoms.append(g)
        text_x0 = x0 + icon_h + ICON_GAP
    elif layout_eff == "icon-right" and has_icon:
        icon_geoms.append(icon_at(x1 - icon_h / 2, icon_h))
        text_x1 = x1 - icon_h - ICON_GAP
    elif layout_eff == "icon-both" and has_icon:
        icon_geoms += [icon_at(x0 + icon_h / 2, icon_h), icon_at(x1 - icon_h / 2, icon_h)]
        text_x0, text_x1 = x0 + icon_h + ICON_GAP, x1 - icon_h - ICON_GAP
        align = "center"
    elif layout_eff == "icon-only" and has_icon:
        icon_geoms.append(icon_at(0, icon_h))
    elif layout_eff == "text-only":
        align = "center" if lab.text_align == "left" else lab.text_align
    text, info = None, []
    if layout_eff != "icon-only":
        if text_x1 - text_x0 < 4:
            issues.append(checks.Issue("overflow", "No room for text beside the icon.", severity="error"))
        text, info = _place_text(lines, font_id, text_x0, text_x1, avail_h, lab.cap_height, align, issues)
    parts = [g for g in icon_geoms if g is not None] + ([text] if text is not None else [])
    content = union(parts)
    if lab.thicken:
        content = thicken(content, lab.thicken)
    content = clean(content, min_area=0.02, simplify=0.01)
    inset = body.buffer(-0.6)
    if not content.is_empty and not content.within(inset.buffer(1e-6)):
        issues.append(checks.Issue("edge", "Content runs within 0.6 mm of the label edge (clipped).",
                                   severity="warn"))
        content = content.intersection(inset)
    # minimum features: text and icon separately so icon-feature tolerance is honest
    if text is not None:
        tg = clean(thicken(text, lab.thicken) if lab.thicken else text, 0.02, 0.01)
        issues += checks.check_content(tg, what="Text")
    for ig in icon_geoms:
        if ig is not None:
            ig2 = clean(thicken(ig, lab.thicken) if lab.thicken else ig, 0.02, 0.01)
            ok, frac = checks.icon_feature_ok(ig2)
            if not ok:
                c = ig2.representative_point()
                issues.append(checks.Issue("feature", f"Icon: {frac * 100:.0f}% of the area is thinner than "
                                           f"{PR.MIN_ICON_FEATURE} mm", c.x, c.y, fix="thicken"))
    if lab.length < 10:
        issues.append(checks.Issue("fit", "Label is shorter than 10 mm.", severity="error"))
    return Composed(lab, plate, body, content, issues, info, batch.style_of(lab), batch.depth_of(lab), font_id)
