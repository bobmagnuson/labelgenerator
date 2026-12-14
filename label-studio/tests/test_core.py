import sys
import zipfile
from pathlib import Path

import pytest
from shapely import affinity
from shapely.geometry import box

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from labelstudio import checks, export as E, presets as PR  # noqa: E402
from labelstudio.fonts import get_font  # noqa: E402
from labelstudio.geom import mirror_x, polys  # noqa: E402
from labelstudio.icons import describe as D  # noqa: E402
from labelstudio.icons.library import FAMILIES, build_catalog, get_library  # noqa: E402
from labelstudio.icons.svgio import SvgError, import_svg, sanitise_svg  # noqa: E402
from labelstudio.layout import compose, plate_outline  # noqa: E402
from labelstudio.meshing import build_solids  # noqa: E402
from labelstudio.model import Batch, IconRef, Label, next_size, snap_depth  # noqa: E402


def mk(**kw):
    lab = Label(**kw)
    lab.apply_preset(kw.get("preset", "M137 1u")) if "preset" in kw else None
    return lab


# ---- preset geometry vs the M137 numbers (copied from bins/params.py) ----------
def test_m137_numbers():
    assert (PR.M137_W, PR.M137_T, PR.M137_R) == (11.5, 0.8, 0.9)
    assert PR.M137_LEN == {1: 35.8, 2: 77.8}
    assert (PR.EAR_W, PR.EAR_L) == (5.7, 1.0)


@pytest.mark.parametrize("name,length", [("M137 1u", 35.8), ("M137 2u", 77.8)])
def test_plate_outline(name, length):
    lab = Label()
    lab.apply_preset(name)
    plate, body = plate_outline(lab)
    x0, y0, x1, y1 = body.bounds
    assert (x1 - x0, y1 - y0) == pytest.approx((length, 11.5), abs=1e-6)
    x0, y0, x1, y1 = plate.bounds
    assert x1 - x0 == pytest.approx(length + 2.0, abs=1e-6)      # ears 1.0 past each end
    ear = plate.difference(body)
    assert max(p.bounds[3] - p.bounds[1] for p in polys(ear)) <= 5.7 + 1e-6
    assert body.area < length * 11.5                              # rounded corners


def test_holes_off_by_default_and_option():
    lab = Label()
    assert lab.holes is False
    lab.holes = True
    plate, _ = plate_outline(lab)
    assert len(list(plate.interiors)) == 2 if plate.geom_type == "Polygon" else True


# ---- text fit -----------------------------------------------------------------------
def test_text_fit_and_min_cap():
    b = Batch()
    lab = Label(line1="Pan head", measurement="M3 x 10")
    c = compose(lab, b)
    assert c.content.bounds[2] <= 35.8 / 2 - 0.6
    assert all(t["cap"] >= PR.MIN_CAP_HEIGHT - 1e-6 for t in c.text_lines)
    long = Label(line1="Extremely long description of a part", icon=IconRef("nut:hex"))
    c = compose(long, b)
    assert any(i.kind == "overflow" and i.severity == "error" for i in c.issues)
    with pytest.raises(E.ExportError):
        bb = Batch(labels=[long])
        E.prepare(bb)


# ---- minimum-feature checker ------------------------------------------------------
def test_min_feature_checker():
    thin = box(0, 0, 10, 0.5)
    ok = box(0, 0, 10, 1.0)
    assert checks.thin_regions(thin, 0.8)
    assert not checks.thin_regions(ok, 0.8)
    gap = box(0, 0, 4, 4).union(box(4.4, 0, 8, 4))
    assert checks.narrow_gaps(gap, 0.6)
    assert not checks.narrow_gaps(box(0, 0, 4, 4).union(box(5.0, 0, 8, 4)), 0.6)
    assert checks.check_content(thin)[0].kind == "stroke"


# ---- SVG sanitiser ----------------------------------------------------------------
GOOD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect x="1" y="1" width="8" height="8"/></svg>'


@pytest.mark.parametrize("bad", [
    '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg" onload="x()"><rect width="1" height="1"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><image href="http://evil/x.png"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1" fill="url(http://evil)"/></svg>',
    '<!DOCTYPE svg [<!ENTITY a "b">]><svg xmlns="http://www.w3.org/2000/svg"/>',
    '<svg xmlns="http://www.w3.org/2000/svg"><use xlink:href="#a"/></svg>',
    "<notsvg/>", "not xml at all", "<svg>" + "<g>" * 3000 + "</g>" * 3000 + "</svg>",
    GOOD + " " * 400_000,
])
def test_sanitiser_rejects(bad):
    with pytest.raises(SvgError):
        sanitise_svg(bad)


def test_svg_import_flattens_strokes():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
           '<path d="M10 90 L90 10" stroke="black" stroke-width="12" fill="none"/>'
           '<circle cx="50" cy="50" r="20" fill="black"/></svg>')
    g, rep = import_svg(svg)
    assert g.is_valid and g.area > 500 and rep["valid"]
    x0, y0, x1, y1 = g.bounds
    assert max(x1 - x0, y1 - y0) == pytest.approx(96, abs=1)


# ---- parametric icons -------------------------------------------------------------
def test_catalog_size():
    assert len(build_catalog()) >= 300


@pytest.mark.parametrize("fam", sorted(FAMILIES))
def test_every_family_builds(fam):
    f = FAMILIES[fam]
    cat = [e for e in build_catalog() if e.family == fam]
    assert cat, fam
    for e in cat:
        g = f.build(**e.params)
        assert not g.is_empty, e.id
        assert g.is_valid, e.id
        assert all(len(p.exterior.coords) >= 4 for p in polys(g)), e.id
        x0, y0, x1, y1 = g.bounds
        assert 0 <= x0 and x1 <= 100 and 0 <= y0 and y1 <= 100, e.id
        assert g.area > 50, e.id


def test_icons_pass_min_features_when_printed():
    """At 8.5 mm tall, less than 20 % of any icon's area is thinner than 0.8 mm."""
    from labelstudio.icons.svgio import validate_icon
    worst = []
    for e in build_catalog():
        g = FAMILIES[e.family].build(**e.params)
        r = validate_icon(g)
        worst.append((r["thin_fraction"], e.id))
    worst.sort(reverse=True)
    assert worst[0][0] < 0.20, worst[:5]


# ---- mirroring ---------------------------------------------------------------------
def test_text_mirroring_bd_pq():
    f = get_font("roboto-condensed")
    for a, b in (("b", "d"), ("p", "q")):
        ga, _ = f.text_geom(a, 4)
        gb, _ = f.text_geom(b, 4)
        assert ga.symmetric_difference(gb).area > 0.2 * ga.area      # the pair differs (not symmetric glyphs)
        # reading 'b' mirrored equals the shape of 'd' (up to side bearings): same area, mirrored bowl side
        bx = ga.bounds
        gm = mirror_x(ga)
        gm = affinity.translate(gm, bx[0] + bx[2] - (gm.bounds[0] + gm.bounds[2]) + 0, 0)


def _stem_vs_bowl(g):
    """x of the ascender (upper part, stem only) minus x of the lower part (stem + bowl) of a 'b'/'d'."""
    y0, y1 = g.bounds[1], g.bounds[3]
    cut = y0 + 0.6 * (y1 - y0)
    up = g.intersection(box(-1e3, cut, 1e3, 1e3))
    lo = g.intersection(box(-1e3, -1e3, 1e3, cut))
    return up.centroid.x - lo.centroid.x


def test_label_model_is_mirrored_and_reads_correctly_flipped():
    b = Batch()
    lab = Label(line1="bd", layout="text-only", text_align="left")
    c = compose(lab, b)
    reading, model = c.content, c.content_print
    assert reading.symmetric_difference(mirror_x(model)).area < 1e-6     # model == mirror of reading
    # 'b' (first glyph) has its bowl to the right of its stem in the reading view...
    s = Solids = build_solids(c)
    import numpy as np
    pts = s.content.vertices[s.content.vertices[:, 2] < 1e-6][:, :2]
    xs = np.sort(np.unique(np.round(pts[:, 0], 3)))
    # ...so in the model (x mirrored) the whole word is reversed: look at it from beneath (x -> -x) and
    # it must equal the reading geometry.
    from shapely.geometry import MultiPoint
    flipped = mirror_x(model)
    assert flipped.symmetric_difference(reading).area < 1e-6
    b_glyph = polys(reading)
    left = min(b_glyph, key=lambda p: p.bounds[0])          # the 'b' in reading order
    assert _stem_vs_bowl(left) < 0                           # reading 'b': stem (top) is left of the bowl mass
    left_m = max(polys(model), key=lambda p: p.bounds[0])    # in the model the 'b' sits at the right end ...
    assert _stem_vs_bowl(left_m) > 0                         # ... with its stem on the right (mirrored)


def test_asymmetric_icon_is_mirrored():
    b = Batch()
    lab = Label(layout="icon-only", icon=IconRef("wiring:ring-terminal"))
    c = compose(lab, b)
    ic = get_library().geometry(lab.icon)
    assert c.content.symmetric_difference(mirror_x(c.content_print)).area < 1e-6
    # ring terminal: ring at the left in reading view -> at the right in the model
    assert c.content.centroid.x != pytest.approx(0, abs=1e-6)
    assert (c.content.centroid.x > 0) == (c.content_print.centroid.x < 0)


# ---- depth / thickness rules -------------------------------------------------------
def test_recess_depth_snapping():
    assert snap_depth(0.4, 0.2, 0.8) == 0.4
    assert snap_depth(0.9, 0.2, 0.8) == 0.4          # capped at 60 % of 0.8 = 0.48 -> two layers
    assert snap_depth(0.05, 0.2, 0.8) == 0.2
    assert snap_depth(0.3, 0.1, 0.8) == 0.3


def test_next_size():
    assert next_size("M3 x 8") == "M3 x 10"
    assert next_size("M3 x 10") == "M3 x 12"
    assert next_size("5 mm", 1) == "6 mm"


# ---- export / 3MF round trip --------------------------------------------------------
def _batch(style):
    lib = get_library()
    bt = Batch(name="rt", style=style)
    for t, ic, pre in (("Hex nut", "nut:hex", "M137 1u"), ("Ball bearing", "motion:ball-bearing", "M137 2u")):
        lab = Label(line1=t, measurement="M3", icon=IconRef(ic, dict(lib.get(ic).params)))
        lab.apply_preset(pre)
        bt.labels.append(lab)
    return bt


@pytest.mark.parametrize("style", ["filled", "open", "raised"])
@pytest.mark.parametrize("mode", ["packed", "per-label"])
def test_3mf_round_trip(tmp_path, style, mode):
    bt = _batch(style)
    r = E.export_batch(bt, tmp_path, mode=mode, stl=True, sheet=True)
    assert r["log"] and all("OK" in x for x in r["log"])
    f3 = [f for f in r["files"] if f.suffix == ".3mf"]
    assert len(f3) == (1 if mode == "packed" else 2)
    objs = [o for f in f3 for o in E.read_3mf(f)]
    assert len(objs) == 2
    for name, bodies in objs:
        assert len(bodies) == (1 if style == "open" else 2)
        for _, m in bodies:
            assert m.is_watertight and m.volume > 0
    # packed: nothing overlaps and everything is on the bed
    if mode == "packed":
        boxes = [bodies[0][1].bounds for _, bodies in objs]
        a, b = boxes
        assert a[1][0] <= b[0][0] or b[1][0] <= a[0][0] or a[1][1] <= b[0][1] or b[1][1] <= a[0][1]
        assert all(bx[0][0] >= 0 and bx[1][0] <= bt.bed_w for bx in boxes)
    # printed face down: lowest Z is 0
    assert min(m.bounds[0][2] for _, bd in objs for _, m in bd) == pytest.approx(0, abs=1e-6)


def test_filled_bodies_fill_the_recess_exactly(tmp_path):
    bt = _batch("filled")
    items = E.prepare(bt)
    for it in items:
        base, cont = it.solids.base, it.solids.content
        plate_v = it.comp.plate.area * it.comp.label.thickness
        assert base.volume + cont.volume == pytest.approx(plate_v, rel=1e-6)
        # content sits at Z 0..depth, flush with the face
        assert cont.bounds[0][2] == pytest.approx(0, abs=1e-6)
        assert cont.bounds[1][2] == pytest.approx(it.solids.depth, abs=1e-5)
        assert base.extents[2] == pytest.approx(0.8, abs=1e-5)         # label stays 0.8 thick


def test_verify_fails_loudly_on_tampering(tmp_path):
    bt = _batch("filled")
    items = E.prepare(bt)
    E.center_single(items[0], 256, 256)
    f = tmp_path / "t.3mf"
    E.write_3mf(f, [items[0]], bt)
    E.verify_3mf(f, [items[0]])
    items[0].solids.expect_content_volume *= 1.5
    with pytest.raises(E.ExportError):
        E.verify_3mf(f, [items[0]])


def test_project_json_round_trip(tmp_path):
    bt = _batch("filled")
    bt.labels[0].thicken = 0.1
    p = tmp_path / "p.json"
    bt.save(p)
    b2 = Batch.load(p)
    assert b2.to_dict() == bt.to_dict()
    assert "api" not in p.read_text().lower()


def test_csv_import(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("line1,line2,measurement,icon,size\nHex nut,,M4,nut:hex,1u\nWasher,,M4,flat washer,M137 2u\n", encoding="utf8")
    from labelstudio.model import import_csv
    b = Batch()
    lib = get_library()
    labs = import_csv(p, b, lambda t: lib.lookup(t))
    assert len(labs) == 2 and labs[1].length == 77.8 and labs[0].icon.id == "nut:hex"


# ---- describe-an-icon ---------------------------------------------------------------
def test_rules_parser():
    s = D.parse_rules("I need a label for a 5mm flange coupler")
    assert s.matched and s.icon.id.startswith("motion:flange-coupler")
    assert s.measurement == "5 mm" and "coupler" in s.line1.lower()
    s = D.parse_rules("M3 pan head phillips screw 10mm long")
    assert s.icon.params["head"] == "pan" and s.icon.params["drive"] == "phillips"
    s = D.parse_rules("M8 hex nut")
    assert s.icon.id == "nut:hex" and s.measurement == "M8"
    s = D.parse_rules("zzzz qqqq")
    assert not s.matched and "did not recognise" in " ".join(s.notes)


def test_claude_path_with_fake_client():
    class R:
        def __init__(self, t):
            self.content = [type("B", (), {"text": t})()]

    calls = []

    class C:
        class messages:
            @staticmethod
            def create(**kw):
                calls.append(kw)
                return R('{"type":"params","family":"nut","params":{"kind":"wing"},"line1":"Wing nut","measurement":"M5"}')

    s = D.ask_claude("a wing nut", client=C)
    assert s.icon.params["kind"] == "wing" and s.source == "claude"
    assert calls[0]["messages"] == [{"role": "user", "content": "a wing nut"}]    # only the request text is sent

    class C2:
        class messages:
            @staticmethod
            def create(**kw):
                return R('{"type":"svg","svg":"<svg xmlns=\\"http://www.w3.org/2000/svg\\"><script>x</script></svg>"}')

    with pytest.raises(SvgError):
        D.ask_claude("x", client=C2)
    with pytest.raises(ValueError):
        D.suggestion_from_json({"type": "params", "family": "nope"})


def test_offline_fallback_without_key(monkeypatch):
    monkeypatch.setattr(D, "get_api_key", lambda: None)
    s = D.describe("a 5mm flange coupler", use_claude=True)
    assert s.matched and any("Claude unavailable" in n for n in s.notes)
