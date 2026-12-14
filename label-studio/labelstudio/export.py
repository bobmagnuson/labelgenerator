"""Export: multi-colour 3MF (per label or packed plate), STL pairs, preview sheet, verification.

3MF layout: one <object> per body (mesh, with a basematerials colour), one wrapper
<object> per label that lists its bodies as <components>, and one <item> per label in
<build> with a translation. Bambu/Orca part->extruder assignment is written to
Metadata/model_settings.config. Verification re-reads the written file with an
independent parser and fails loudly (ExportError) on any mismatch.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from . import presets as PR
from .geom import polys
from .layout import Composed, compose
from .meshing import Solids, build_solids
from .model import Batch

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"


class ExportError(RuntimeError):
    pass


@dataclass
class Item:
    name: str
    comp: Composed
    solids: Solids
    x: float = 0.0       # translation of the wrapper on the plate (bbox min corner placed here)
    y: float = 0.0


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-") or "label"


def prepare(batch: Batch, library=None) -> list:
    items = []
    used = set()
    for i, lab in enumerate(batch.labels, 1):
        c = compose(lab, batch, library)
        errs = [x for x in c.issues if x.severity == "error"]
        if errs:
            raise ExportError(f"label {i} ({lab.title()}): {errs[0].message}")
        base = slug(lab.name or lab.title())[:40]
        name = f"{i:02d}-{base}"
        while name in used:
            name += "_"
        used.add(name)
        items.append(Item(name, c, build_solids(c)))
    return items


# ---------------------------------------------------------------- packing
def pack(items: list, bed_w: float, bed_h: float, spacing: float) -> list:
    """Shelf-pack by bounding box. Returns a list of plates (lists of items); sets item.x / item.y
    to the position of each bbox's lower-left corner on the bed."""
    plates, cur = [], []
    x = y = rowh = spacing
    for it in sorted(items, key=lambda i: (-i.solids.base.extents[1], i.name)):
        w, h = it.solids.base.extents[0], it.solids.base.extents[1]
        if w + 2 * spacing > bed_w or h + 2 * spacing > bed_h:
            raise ExportError(f"{it.name} ({w:.1f} x {h:.1f}) does not fit the {bed_w:g} x {bed_h:g} bed")
        if x + w + spacing > bed_w:
            x, y, rowh = spacing, y + rowh + spacing, 0.0
        if y + h + spacing > bed_h:
            plates.append(cur)
            cur, x, y, rowh = [], spacing, spacing, 0.0
        it.x, it.y = x, y
        cur.append(it)
        x += w + spacing
        rowh = max(rowh, h)
    if cur:
        plates.append(cur)
    return plates


def center_single(it: Item, bed_w, bed_h):
    w, h = it.solids.base.extents[:2]
    it.x, it.y = (bed_w - w) / 2, (bed_h - h) / 2


# ---------------------------------------------------------------- 3MF
def _mesh_xml(m: trimesh.Trimesh) -> str:
    v = np.asarray(m.vertices)
    f = np.asarray(m.faces)
    vs = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in v)
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    return f"<mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh>"


def _hex(c: str) -> str:
    c = c.strip().lstrip("#")
    return "#" + c.upper()[:6] + "FF"


def write_3mf(path: Path, items: list, batch: Batch, plate_name: str = "") -> None:
    res, build, cfg = [], [], []
    oid = 1
    mats = (f'<basematerials id="{oid}"><base name="Base" displaycolor="{_hex(batch.base_color)}"/>'
            f'<base name="Content" displaycolor="{_hex(batch.content_color)}"/></basematerials>')
    res.append(mats)
    mat_id = oid
    oid += 1
    for it in items:
        s = it.solids
        bodies = [("Base plate", s.base, 0)]
        if s.content is not None:
            bodies.append(("Content", s.content, 1))
        ids = []
        for nm, m, pi in bodies:
            res.append(f'<object id="{oid}" type="model" name="{escape(it.name)} {nm}" pid="{mat_id}" pindex="{pi}">'
                       f'{_mesh_xml(m)}</object>')
            ids.append((oid, nm, pi))
            oid += 1
        comps = "".join(f'<component objectid="{i}"/>' for i, _, _ in ids)
        res.append(f'<object id="{oid}" type="model" name="{escape(it.name)}"><components>{comps}</components></object>')
        # place so that the bbox minimum corner lands at (x, y); mesh min is at bounds[0]
        b0 = s.base.bounds[0]
        tx, ty = it.x - b0[0], it.y - b0[1]
        build.append(f'<item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {tx:.5f} {ty:.5f} 0" printable="1"/>')
        parts = "".join(
            f'<part id="{i}" subtype="normal_part"><metadata key="name" value="{escape(nm)}"/>'
            f'<metadata key="extruder" value="{pi + 1}"/></part>' for i, nm, pi in ids)
        cfg.append(f'<object id="{oid}"><metadata key="name" value="{escape(it.name)}"/>{parts}</object>')
        oid += 1
    meta = (f'<metadata name="Title">{escape(plate_name or batch.name)}</metadata>'
            f'<metadata name="Application">Label Studio</metadata>'
            f'<metadata name="Description">Print face down. Content colour occupies Z 0..'
            f'{items[0].solids.content_layers_z[1]:g} mm; base colour above.</metadata>')
    model = (f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" xmlns="{NS}">'
             f'{meta}<resources>{"".join(res)}</resources><build>{"".join(build)}</build></model>')
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '<Default Extension="config" ContentType="text/xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    settings = f'<?xml version="1.0" encoding="UTF-8"?><config>{"".join(cfg)}</config>'
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", settings)


def read_3mf(path: Path) -> list:
    """Independent reader: returns [(name, [(body name, Trimesh in plate coordinates)])]."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    ns = {"m": NS}
    objs = {}
    for o in root.find("m:resources", ns).findall("m:object", ns):
        objs[o.get("id")] = o
    out = []
    for it in root.find("m:build", ns).findall("m:item", ns):
        t = [float(x) for x in it.get("transform", "1 0 0 0 1 0 0 0 1 0 0 0").split()]
        off = np.array(t[9:12])
        o = objs[it.get("objectid")]
        bodies = []
        for c in o.find("m:components", ns).findall("m:component", ns):
            bo = objs[c.get("objectid")]
            mesh = bo.find("m:mesh", ns)
            v = np.array([[float(x.get("x")), float(x.get("y")), float(x.get("z"))]
                          for x in mesh.find("m:vertices", ns)])
            f = np.array([[int(x.get("v1")), int(x.get("v2")), int(x.get("v3"))]
                          for x in mesh.find("m:triangles", ns)])
            m = trimesh.Trimesh(v + off, f, process=False)
            bodies.append((bo.get("name"), m))
        out.append((o.get("name"), bodies))
    return out


def verify_3mf(path: Path, items: list, tol: float = 1e-3) -> list:
    """Reload the file; raise ExportError unless every body is watertight, correctly sized and the right volume."""
    got = read_3mf(path)
    if len(got) != len(items):
        raise ExportError(f"{path.name}: {len(got)} objects, expected {len(items)}")
    byname = {n: b for n, b in got}
    log = []
    for it in items:
        bodies = byname.get(it.name)
        if bodies is None:
            raise ExportError(f"{path.name}: object {it.name} missing")
        want = 2 if it.solids.content is not None else 1
        if len(bodies) != want:
            raise ExportError(f"{it.name}: {len(bodies)} bodies, expected {want}")
        lab = it.comp.label
        exp = [it.solids.expect_base_volume] + ([it.solids.expect_content_volume] if want == 2 else [])
        for (bn, m), ev in zip(bodies, exp):
            if not (m.is_watertight and m.is_winding_consistent):
                raise ExportError(f"{it.name}/{bn}: not watertight")
            if abs(m.volume - ev) > tol * max(ev, 1.0):
                raise ExportError(f"{it.name}/{bn}: volume {m.volume:.4f} vs model {ev:.4f}")
        ext = bodies[0][1].extents.copy()
        zs = np.concatenate([m.vertices[:, 2] for _, m in bodies])
        ext[2] = zs.max() - zs.min()
        ex_len = lab.length + (2 * PR.EAR_L if lab.ears else 0)
        if abs(ext[0] - ex_len) > 0.02 or abs(ext[1] - lab.width) > 0.02 or abs(ext[2] - it.solids.thickness) > 0.01:
            raise ExportError(f"{it.name}: size {ext.round(3).tolist()} vs model "
                              f"{[ex_len, lab.width, it.solids.thickness]}")
        if abs(min(m.bounds[0][2] for _, m in bodies)) > 1e-6:
            raise ExportError(f"{it.name}: face is not on Z=0")
        if want == 2:
            total = bodies[0][1].volume + bodies[1][1].volume
            plate_v = it.comp.plate.area * lab.thickness
            if it.solids.style == "filled" and abs(total - plate_v) > tol * plate_v:
                raise ExportError(f"{it.name}: base + content volume {total:.4f} != plate {plate_v:.4f} (gap or overlap)")
        log.append(f"{it.name}: OK ({want} bodies, {ext.round(2).tolist()} mm)")
    return log


# ---------------------------------------------------------------- STL + sheet
def write_stl(dirpath: Path, it: Item) -> list:
    dirpath.mkdir(parents=True, exist_ok=True)
    out = []
    for nm, m in (("base", it.solids.base), ("content", it.solids.content)):
        if m is None:
            continue
        f = dirpath / f"{it.name}.{nm}.stl"
        m.export(f)
        r = trimesh.load(f, force="mesh")
        if not r.is_watertight or abs(r.volume - m.volume) > 1e-3 * max(m.volume, 1):
            raise ExportError(f"{f.name}: STL re-read failed (watertight={r.is_watertight})")
        out.append(f)
    return out


def preview_sheet(items: list, batch: Batch, path: Path, view: str = "reading", px_per_mm: float = 14) -> None:
    """PNG or PDF contact sheet of every label (to scale), reading view or print view."""
    margin, gap, cols = 30, 22, 2
    ws = [it.comp.label.length + 2 * PR.EAR_L for it in items]
    cw = int(max(ws) * px_per_mm) + 2 * 12
    ch = int((max(it.comp.label.width for it in items) + 4) * px_per_mm) + 28
    rows = (len(items) + cols - 1) // cols
    img = Image.new("RGB", (margin * 2 + cols * cw + (cols - 1) * gap, margin * 2 + rows * ch), "white")
    d = ImageDraw.Draw(img)
    base, ink = batch.base_color, batch.content_color

    def pts(g, ox, oy):
        return [(ox + x * px_per_mm, oy - y * px_per_mm) for x, y in g.coords]

    for k, it in enumerate(items):
        ox = margin + (k % cols) * (cw + gap) + cw / 2
        oy = margin + (k // cols) * ch + 26 + it.comp.label.width / 2 * px_per_mm
        plate, content = (it.comp.plate, it.comp.content) if view == "reading" else (it.comp.plate_print, it.comp.content_print)
        for p in polys(plate):
            d.polygon(pts(p.exterior, ox, oy), fill=base)
        for p in polys(content):
            d.polygon(pts(p.exterior, ox, oy), fill=ink if it.solids.style != "open" else "#808080")
            for h in p.interiors:
                d.polygon(pts(h, ox, oy), fill=base)
        d.text((ox - cw / 2 + 6, oy - it.comp.label.width / 2 * px_per_mm - 20),
               f"{it.name}  [{it.comp.label.preset}, {it.solids.style}, depth {it.solids.depth:g}]", fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".pdf":
        img.save(path, "PDF", resolution=px_per_mm * 25.4)
    else:
        img.save(path)


# ---------------------------------------------------------------- batch export
def notes_text(items: list, batch: Batch) -> str:
    lines = ["Label Studio export notes", "",
             "Labels print FACE DOWN on the bed (face at Z=0). Text and icons are mirrored in the model.",
             f"Layer height setting: {batch.layer_height} mm. Colours: base {batch.base_color}, content {batch.content_color}.", ""]
    for it in items:
        s = it.solids
        z0, z1 = s.content_layers_z
        what = {"filled": f"filled recess: swap to the content colour at Z 0, back to base at Z {z1:g}",
                "open": f"open recess {s.depth:g} mm deep: single colour",
                "raised": f"raised: content colour Z 0..{z1:g}, base above"}[s.style]
        lines.append(f"{it.name}: {it.comp.label.preset}, thickness {s.thickness:g}, {what}")
    return "\n".join(lines) + "\n"


def export_batch(batch: Batch, outdir: Path, mode: str = "packed", stl: bool = True,
                 sheet: bool = True, library=None) -> dict:
    """mode: 'packed' (one 3MF per bed) or 'per-label'. Returns {'files': [...], 'log': [...]}."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if not batch.labels:
        raise ExportError("the batch is empty")
    items = prepare(batch, library)
    files, log = [], []
    if mode == "per-label":
        for it in items:
            center_single(it, batch.bed_w, batch.bed_h)
            f = outdir / f"{it.name}.3mf"
            write_3mf(f, [it], batch, it.name)
            log += verify_3mf(f, [it])
            files.append(f)
    else:
        plates = pack(items, batch.bed_w, batch.bed_h, batch.spacing)
        for n, pl in enumerate(plates, 1):
            f = outdir / (f"{slug(batch.name)}_plate{n}.3mf" if len(plates) > 1 else f"{slug(batch.name)}.3mf")
            write_3mf(f, pl, batch, f"{batch.name} plate {n}")
            log += verify_3mf(f, pl)
            files.append(f)
    if stl:
        for it in items:
            files += write_stl(outdir / "stl", it)
    if sheet:
        for ext in ("png", "pdf"):
            f = outdir / f"{slug(batch.name)}_preview.{ext}"
            preview_sheet(items, batch, f)
            files.append(f)
    nf = outdir / f"{slug(batch.name)}_notes.txt"
    nf.write_text(notes_text(items, batch), encoding="utf8")
    files.append(nf)
    return dict(files=files, log=log, items=items)
