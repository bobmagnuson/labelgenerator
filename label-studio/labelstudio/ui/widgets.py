"""Preview widgets (2-D to scale with mm grid and nozzle line, 3-D painter's-algorithm view) and helpers."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF)
from PySide6.QtWidgets import QWidget

from .. import presets as PR
from ..geom import polys


def geom_path(g, flip_y=True) -> QPainterPath:
    """shapely -> QPainterPath (even-odd), y flipped for screen coordinates."""
    path = QPainterPath()
    path.setFillRule(Qt.OddEvenFill)
    s = -1.0 if flip_y else 1.0
    for p in polys(g):
        for ring in [p.exterior, *p.interiors]:
            pts = list(ring.coords)
            path.moveTo(pts[0][0], s * pts[0][1])
            for x, y in pts[1:]:
                path.lineTo(x, s * y)
            path.closeSubpath()
    return path


def render_geom_icon(g, size=64, color="#222", bg=None) -> QIcon:
    """Icon geometry in the 0..100 box -> QIcon."""
    pm = QPixmap(size, size)
    pm.fill(QColor(bg) if bg else Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    k = size / 100.0
    p.scale(k, k)
    p.translate(0, 100)
    p.drawPath(geom_path(g, flip_y=True))
    p.end()
    return QIcon(pm)


class Preview2D(QWidget):
    """Label to scale. 'reading' = as seen flipped over (unmirrored); 'print' = as it sits on the bed."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.comp = None
        self.view = "reading"
        self.batch = None
        self.zoom = 1.0
        self.dark = True
        self.setMinimumSize(420, 220)
        self.setFocusPolicy(Qt.StrongFocus)

    def set_comp(self, comp, batch):
        self.comp, self.batch = comp, batch
        self.update()

    def wheelEvent(self, e):
        self.zoom = max(0.4, min(4.0, self.zoom * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.dark
        p.fillRect(self.rect(), QColor("#1e1f22" if dark else "#f4f4f4"))
        c = self.comp
        if c is None:
            p.setPen(QColor("#888"))
            p.drawText(self.rect(), Qt.AlignCenter, "No label selected")
            return
        plate = c.plate if self.view == "reading" else c.plate_print
        content = c.content if self.view == "reading" else c.content_print
        L = c.label.length + 2 * PR.EAR_L + 6
        k = min((self.width() - 20) / L, (self.height() - 70) / (c.label.width + 6)) * self.zoom
        p.save()
        p.translate(self.width() / 2, self.height() / 2 - 8)
        p.scale(k, k)
        # mm grid
        gx, gy = (L / 2 + 2), (c.label.width / 2 + 5)
        grid = QPen(QColor("#33363b" if dark else "#dcdcdc"))
        grid.setCosmetic(True)
        p.setPen(grid)
        for i in range(-int(gx), int(gx) + 1):
            p.drawLine(QPointF(i, -gy), QPointF(i, gy))
        for j in range(-int(gy), int(gy) + 1):
            p.drawLine(QPointF(-gx, j), QPointF(gx, j))
        major = QPen(QColor("#4a4e55" if dark else "#bbb"))
        major.setCosmetic(True)
        p.setPen(major)
        for i in range(-int(gx) // 5 * 5, int(gx) + 1, 5):
            p.drawLine(QPointF(i, -gy), QPointF(i, gy))
        # plate
        base = QColor(self.batch.base_color if self.batch else "#151515")
        ink = QColor(self.batch.content_color if self.batch else "#f2f2f2")
        if c.style == "open":
            ink = QColor("#8a8a8a")
        pen = QPen(QColor("#888"))
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(base)
        p.drawPath(geom_path(plate))
        p.setPen(Qt.NoPen)
        p.setBrush(ink)
        p.drawPath(geom_path(content))
        # violations
        for i in c.issues:
            if i.kind in ("stroke", "gap", "feature") and (i.x or i.y):
                x = i.x if self.view == "reading" else -i.x
                col = QColor("#ff5050") if i.kind == "stroke" else QColor("#ffb000")
                pn = QPen(col)
                pn.setCosmetic(True)
                pn.setWidthF(1.5)
                p.setPen(pn)
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(x, -i.y), 0.6, 0.6)
        p.restore()
        # nozzle legend: a 0.4 mm line and the 0.8 mm minimum stroke, to the same scale
        p.setPen(QColor("#aaa" if dark else "#444"))
        f = QFont(self.font())
        f.setPointSize(8)
        p.setFont(f)
        y = self.height() - 22
        x = 14
        p.fillRect(QRectF(x, y, 0.4 * k, 6), QColor("#4fc3f7"))
        p.drawText(int(x + 0.4 * k + 6), y + 7, "0.4 mm nozzle line")
        x2 = x + 150
        p.fillRect(QRectF(x2, y, 0.8 * k, 6), QColor("#81c784"))
        p.drawText(int(x2 + 0.8 * k + 6), y + 7, "0.8 mm minimum stroke")
        txt = f"{'Reading view (flipped over)' if self.view == 'reading' else 'Print view (on the bed, mirrored)'}   scale {k:.1f} px/mm"
        p.drawText(14, 16, txt)
        if c.issues:
            p.setPen(QColor("#ff8a80"))
            p.drawText(14, 32, f"{len(c.issues)} warning(s): red = thin stroke, amber = narrow gap / feature")


class Preview3D(QWidget):
    """Flat-shaded software view of the printed label (face down on the bed). Drag to rotate."""

    def __init__(self):
        super().__init__()
        self.meshes = []     # [(vertices, faces, QColor)]
        self.yaw, self.pitch = -0.5, 0.9
        self._last = None
        self.setMinimumSize(420, 220)
        self.dark = True

    def set_solids(self, solids, batch):
        self.meshes = []
        if solids is None:
            self.update()
            return
        for m, col in ((solids.base, batch.base_color), (solids.content, batch.content_color)):
            if m is not None:
                self.meshes.append((np.asarray(m.vertices), np.asarray(m.faces), QColor(col)))
        self.update()

    def mousePressEvent(self, e):
        self._last = e.position()

    def mouseMoveEvent(self, e):
        if self._last is not None:
            d = e.position() - self._last
            self.yaw += d.x() * 0.01
            self.pitch = max(-1.5, min(1.5, self.pitch + d.y() * 0.01))
            self._last = e.position()
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#1e1f22" if self.dark else "#f4f4f4"))
        if not self.meshes:
            return
        allv = np.vstack([m[0] for m in self.meshes])
        ctr = (allv.min(0) + allv.max(0)) / 2
        cy, sy, cp, sp = math.cos(self.yaw), math.sin(self.yaw), math.cos(self.pitch), math.sin(self.pitch)
        Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
        Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        Rm = Rx @ Rz
        ext = (allv.max(0) - allv.min(0))
        k = min(self.width() / (ext[0] * 1.15 + 1), self.height() / (ext[0] * 0.6 + 1)) * 0.95
        tris = []
        for v, f, col in self.meshes:
            w = (v - ctr) @ Rm.T
            tri = w[f]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            nl = np.linalg.norm(n, axis=1, keepdims=True)
            n = n / np.where(nl == 0, 1, nl)
            shade = 0.35 + 0.65 * np.abs(n @ np.array([0.3, -0.4, 0.86]))
            keep = n[:, 2] > -2        # painter's algorithm: draw everything, back to front
            depth = tri[:, :, 2].mean(1)
            for i in np.nonzero(keep)[0]:
                tris.append((depth[i], tri[i], col, shade[i]))
        tris.sort(key=lambda t: t[0])
        p.translate(self.width() / 2, self.height() / 2)
        p.setPen(Qt.NoPen)
        for _, t, col, s in tris:
            c = QColor(int(min(255, col.red() * s)), int(min(255, col.green() * s)), int(min(255, col.blue() * s)))
            p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(x * k, -y * k) for x, y, _ in t]))
        p.setPen(QColor("#999"))
        p.resetTransform()
        p.drawText(12, 18, "Print orientation: face (reading side) down on the bed. Drag to rotate.")
