"""2-D label geometry -> watertight solids in print orientation (face at Z=0, back up)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from shapely.geometry.base import BaseGeometry

from .geom import polys
from .layout import Composed


def extrude(g: BaseGeometry, z0: float, z1: float):
    """Extrude 2-D geometry between z0 and z1 with manifold3d (robust with many holes)."""
    import manifold3d as m3d
    rings = []
    for p in polys(g):
        if p.area < 1e-6:
            continue
        rings.append(np.asarray(p.exterior.coords[:-1], dtype=np.float64))
        rings += [np.asarray(h.coords[:-1], dtype=np.float64) for h in p.interiors]
    if not rings:
        return None
    cs = m3d.CrossSection(rings, m3d.FillRule.EvenOdd)
    mf = cs.extrude(z1 - z0).translate([0.0, 0.0, z0])
    mesh = mf.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def _union(ms):
    ms = [m for m in ms if m is not None]
    if len(ms) == 1:
        return ms[0]
    return trimesh.boolean.union(ms, engine="manifold")


@dataclass
class Solids:
    base: trimesh.Trimesh
    content: trimesh.Trimesh | None
    depth: float                 # recess depth (or raise height for 'raised')
    thickness: float             # overall Z extent
    style: str
    expect_base_volume: float
    expect_content_volume: float
    content_layers_z: tuple      # (z0, z1) of the content colour


def build_solids(c: Composed) -> Solids:
    """Print view: x mirrored, face (reading side) on Z=0, recess grows upward."""
    lab = c.label
    plate = c.plate_print
    content = c.content_print
    T = lab.thickness
    d = c.depth
    if c.style == "raised":
        # content protrudes from the reading face; face down it is the first layers under the plate
        h = min(d, 0.2) if d > 0 else 0.2
        base = extrude(plate, h, h + T)
        cont = extrude(content, 0, h + 0.0) if not content.is_empty else None
        # content footprint is inside the plate; they touch at z = h (shared plane)
        return Solids(base, cont, h, T + h, c.style, plate.area * T,
                      content.area * h if cont is not None else 0.0, (0.0, h))
    if content.is_empty:
        return Solids(extrude(plate, 0, T), None, 0.0, T, c.style, plate.area * T, 0.0, (0.0, 0.0))
    low = extrude(plate.difference(content), 0, d)
    high = extrude(plate, d, T)
    base = _union([low, high])
    if c.style == "open":
        return Solids(base, None, d, T, c.style, (plate.area - content.area) * d + plate.area * (T - d),
                      0.0, (0.0, 0.0))
    cont = extrude(content, 0, d)      # same polygon as the recess: shared boundary, no gap
    return Solids(base, cont, d, T, c.style, (plate.area - content.area) * d + plate.area * (T - d),
                  content.area * d, (0.0, d))


def mesh_report(m: trimesh.Trimesh) -> dict:
    return dict(watertight=bool(m.is_watertight), winding=bool(m.is_winding_consistent),
                volume=float(m.volume), bounds=m.bounds.tolist(), faces=int(len(m.faces)))
