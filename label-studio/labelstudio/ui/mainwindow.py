"""Label Studio main window."""
from __future__ import annotations

import copy
import traceback
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QSplitter, QStackedWidget, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import __version__
from .. import export as E
from .. import presets as PR
from ..fonts import CONDENSED_FONT, FONTS, available
from ..icons import describe as D
from ..icons.library import get_library
from ..layout import compose
from ..meshing import build_solids
from ..model import (Batch, IconRef, Label, LAYOUTS, STYLES, all_presets, duplicate_next, import_csv, next_size,
                     save_user_preset, snap_depth)
from .iconpanel import IconPanel
from .widgets import Preview2D, Preview3D

DARK = """
QWidget { background:#25272b; color:#dcdde0; }
QLineEdit, QPlainTextEdit, QListWidget, QComboBox, QDoubleSpinBox, QSpinBox, QTabWidget::pane { background:#1b1c1f; border:1px solid #3a3d42; }
QPushButton { background:#34373d; border:1px solid #484c53; padding:4px 10px; border-radius:3px; }
QPushButton:hover { background:#3f434a; } QPushButton:pressed { background:#4b8bd6; }
QGroupBox { border:1px solid #3a3d42; margin-top:10px; padding-top:8px; } QGroupBox::title { subcontrol-origin:margin; left:8px; }
QListWidget::item:selected { background:#2f5fa0; } QTabBar::tab { padding:5px 12px; background:#2c2e33; } QTabBar::tab:selected { background:#3b3e45; }
QSplitter::handle { background:#3a3d42; }
"""
LIGHT = """
QWidget { background:#f1f1f2; color:#1c1c1e; }
QLineEdit, QPlainTextEdit, QListWidget, QComboBox, QDoubleSpinBox, QSpinBox, QTabWidget::pane { background:#fff; border:1px solid #c9c9cc; }
QPushButton { background:#e6e6e8; border:1px solid #bdbdc2; padding:4px 10px; border-radius:3px; }
QPushButton:hover { background:#dcdce0; }
QGroupBox { border:1px solid #c9c9cc; margin-top:10px; padding-top:8px; } QGroupBox::title { subcontrol-origin:margin; left:8px; }
QListWidget::item:selected { background:#9ec1f0; color:#000; } QTabBar::tab { padding:5px 12px; background:#e0e0e3; } QTabBar::tab:selected { background:#fff; }
"""


class MainWindow(QMainWindow):
    def __init__(self, batch: Batch | None = None, project: Path | None = None):
        super().__init__()
        self.setWindowTitle("Label Studio")
        self.lib = get_library()
        self.batch = batch or Batch()
        self.project = project
        self.cur = -1
        self.comp = None
        self.settings = QSettings("LabelStudio", "LabelStudio")
        self._loading = False
        self.dirty = False
        self._build()
        self._menus()
        self.apply_theme(self.settings.value("theme", "dark"))
        self.refresh_list(select=0 if self.batch.labels else -1)
        self.resize(1480, 880)
        self._timer = QTimer(self, singleShot=True, interval=120)
        self._timer.timeout.connect(self.recompose)

    # ------------------------------------------------------------------ layout
    def _build(self):
        split = QSplitter(Qt.Horizontal)
        # left: batch
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(6, 6, 6, 6)
        ll.addWidget(QLabel("Batch"))
        self.blist = QListWidget()
        self.blist.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.blist.setDragDropMode(QAbstractItemView.InternalMove)
        self.blist.model().rowsMoved.connect(self._rows_moved)
        ll.addWidget(self.blist, 1)
        grid = [("Add", self.add_label), ("Duplicate", self.dup_label), ("Delete", self.del_label),
                ("Up", lambda: self.move_label(-1)), ("Down", lambda: self.move_label(1)),
                ("Dup + next size", self.dup_next), ("Bulk edit...", self.bulk_edit), ("Import CSV...", self.import_csv)]
        for i in range(0, len(grid), 2):
            r = QHBoxLayout()
            for t, f in grid[i:i + 2]:
                b = QPushButton(t)
                b.clicked.connect(f)
                r.addWidget(b)
            ll.addLayout(r)
        # batch settings
        bs = QGroupBox("Batch settings")
        bf = QFormLayout(bs)
        self.b_style = QComboBox()
        for k, v in STYLES.items():
            self.b_style.addItem(v, k)
        self.b_depth = QDoubleSpinBox()
        self.b_depth.setRange(0.1, 2.0)
        self.b_depth.setSingleStep(0.2)
        self.b_depth.setSuffix(" mm")
        self.b_layer = QDoubleSpinBox()
        self.b_layer.setRange(0.05, 0.6)
        self.b_layer.setSingleStep(0.05)
        self.b_layer.setSuffix(" mm")
        self.b_font = QComboBox()
        for fid in available():
            self.b_font.addItem(FONTS[fid][1], fid)
        self.b_base = QPushButton()
        self.b_content = QPushButton()
        self.b_bed = QLineEdit()
        for w, t in ((self.b_style, "Style"), (self.b_depth, "Recess depth"), (self.b_layer, "Layer height"),
                     (self.b_font, "Font"), (self.b_base, "Base colour"), (self.b_content, "Content colour"),
                     (self.b_bed, "Bed W x H, spacing")):
            bf.addRow(t, w)
        ll.addWidget(bs)
        self.fresh_btn = QPushButton("Start fresh...")
        self.fresh_btn.setToolTip("Empty the batch and restore the default batch settings")
        self.fresh_btn.clicked.connect(self.new)
        ll.addWidget(self.fresh_btn)
        split.addWidget(left)
        # centre: preview
        centre = QWidget()
        cl = QVBoxLayout(centre)
        cl.setContentsMargins(6, 6, 6, 6)
        tb = QHBoxLayout()
        self.view_combo = QComboBox()
        self.view_combo.addItems(["Reading view (flipped over)", "Print view (on the bed)", "3D (print orientation)"])
        tb.addWidget(QLabel("Preview"))
        tb.addWidget(self.view_combo)
        tb.addStretch(1)
        self.status = QLabel("")
        tb.addWidget(self.status)
        cl.addLayout(tb)
        self.stack = QStackedWidget()
        self.p2d = Preview2D()
        self.p3d = Preview3D()
        self.stack.addWidget(self.p2d)
        self.stack.addWidget(self.p3d)
        cl.addWidget(self.stack, 3)
        self.warn = QPlainTextEdit()
        self.warn.setReadOnly(True)
        self.warn.setMaximumHeight(120)
        cl.addWidget(self.warn)
        fixrow = QHBoxLayout()
        self.fix_thicken = QPushButton("Thicken strokes (+0.1 mm)")
        self.fix_condensed = QPushButton("Use condensed font")
        fixrow.addWidget(self.fix_thicken)
        fixrow.addWidget(self.fix_condensed)
        fixrow.addStretch(1)
        cl.addLayout(fixrow)
        split.addWidget(centre)
        # right: editor + icons
        right = QTabWidget()
        right.addTab(self._editor(), "Label")
        self.iconpanel = IconPanel()
        right.addTab(self.iconpanel, "Icons")
        self.right = right
        split.addWidget(right)
        split.setSizes([300, 640, 480])
        # bottom bar
        bottom = QHBoxLayout()
        self.exp_packed = QPushButton("Export 3MF: packed plate")
        self.exp_each = QPushButton("Export 3MF: one per label")
        self.exp_stl = QPushButton("Export STL pairs")
        self.exp_sheet = QPushButton("Preview sheet PNG/PDF")
        for b in (self.exp_packed, self.exp_each, self.exp_stl, self.exp_sheet):
            bottom.addWidget(b)
        bottom.addStretch(1)
        self.exp_msg = QLabel("")
        bottom.addWidget(self.exp_msg)
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 4)
        wl.addWidget(split, 1)
        wl.addLayout(bottom)
        self.setCentralWidget(wrap)
        # signals
        self.blist.currentRowChanged.connect(self.select)
        self.view_combo.currentIndexChanged.connect(self.set_view)
        self.iconpanel.iconChosen.connect(self.icon_chosen)
        self.iconpanel.suggestion.connect(self.accept_suggestion)
        self.fix_thicken.clicked.connect(self.do_thicken)
        self.fix_condensed.clicked.connect(self.do_condensed)
        self.exp_packed.clicked.connect(lambda: self.export("packed"))
        self.exp_each.clicked.connect(lambda: self.export("per-label"))
        self.exp_stl.clicked.connect(self.export_stl)
        self.exp_sheet.clicked.connect(self.export_sheet)
        for w in (self.b_style, self.b_font):
            w.currentIndexChanged.connect(self.batch_changed)
        for w in (self.b_depth, self.b_layer):
            w.valueChanged.connect(self.batch_changed)
        self.b_bed.editingFinished.connect(self.batch_changed)
        self.b_base.clicked.connect(lambda: self.pick_color("base_color", self.b_base))
        self.b_content.clicked.connect(lambda: self.pick_color("content_color", self.b_content))
        self._load_batch_widgets()

    def _editor(self):
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Text")
        f = QFormLayout(g)
        self.e_line1 = QLineEdit()
        self.e_line2 = QLineEdit()
        self.e_meas = QLineEdit()
        self.e_line1.setPlaceholderText("Large line, e.g. Pan head")
        self.e_line2.setPlaceholderText("Smaller line, e.g. Phillips")
        self.e_meas.setPlaceholderText("e.g. M3 x 10, 5 mm")
        for t, x in (("Line 1", self.e_line1), ("Measurement", self.e_meas), ("Line 2 / free text", self.e_line2)):
            f.addRow(t, x)
        self.e_font = QComboBox()
        self.e_font.addItem("(batch default)", None)
        for fid in available():
            self.e_font.addItem(FONTS[fid][1], fid)
        self.e_align = QComboBox()
        self.e_align.addItems(["left", "center", "right"])
        self.e_cap = QDoubleSpinBox()
        self.e_cap.setRange(0, 7)
        self.e_cap.setSpecialValueText("auto")
        self.e_cap.setSuffix(" mm cap")
        self.e_thick = QDoubleSpinBox()
        self.e_thick.setRange(0, 0.5)
        self.e_thick.setSingleStep(0.05)
        self.e_thick.setSuffix(" mm")
        f.addRow("Font", self.e_font)
        f.addRow("Align", self.e_align)
        f.addRow("Line 1 cap height", self.e_cap)
        f.addRow("Thicken content", self.e_thick)
        v.addWidget(g)
        g2 = QGroupBox("Size and style")
        f2 = QFormLayout(g2)
        self.e_preset = QComboBox()
        self.e_w = QDoubleSpinBox()
        self.e_len = QDoubleSpinBox()
        self.e_t = QDoubleSpinBox()
        self.e_r = QDoubleSpinBox()
        for s, lo, hi in ((self.e_w, 5, 60), (self.e_len, 10, 300), (self.e_t, 0.4, 3), (self.e_r, 0, 5)):
            s.setRange(lo, hi)
            s.setDecimals(2)
            s.setSingleStep(0.1)
        self.e_ears = QCheckBox("Slide-in ears (5.7 x 1.0)")
        self.e_holes = QCheckBox("Corner holes (1.5 mm)")
        self.e_layout = QComboBox()
        for k, t in LAYOUTS.items():
            self.e_layout.addItem(t, k)
        self.e_style = QComboBox()
        self.e_style.addItem("(batch default)", None)
        for k, t in STYLES.items():
            self.e_style.addItem(t, k)
        self.e_depth = QDoubleSpinBox()
        self.e_depth.setRange(0, 2)
        self.e_depth.setSingleStep(0.2)
        self.e_depth.setSpecialValueText("batch default")
        self.e_depth.setSuffix(" mm")
        for t, x in (("Preset", self.e_preset), ("Width", self.e_w), ("Length", self.e_len), ("Thickness", self.e_t),
                     ("Corner radius", self.e_r), ("", self.e_ears), ("", self.e_holes), ("Layout", self.e_layout),
                     ("Style", self.e_style), ("Recess depth", self.e_depth)):
            f2.addRow(t, x)
        save = QPushButton("Save size as preset...")
        save.clicked.connect(self.save_preset)
        f2.addRow("", save)
        v.addWidget(g2)
        g3 = QGroupBox("Icon")
        f3 = QFormLayout(g3)
        self.e_icon_name = QLabel("none (pick one in the Icons tab)")
        self.e_isc = QDoubleSpinBox()
        self.e_isc.setRange(0.3, 1.3)
        self.e_isc.setSingleStep(0.05)
        self.e_idx = QDoubleSpinBox()
        self.e_idy = QDoubleSpinBox()
        for s in (self.e_idx, self.e_idy):
            s.setRange(-10, 10)
            s.setSingleStep(0.1)
        self.e_flip = QCheckBox("Flip icon left-right")
        f3.addRow("Icon", self.e_icon_name)
        f3.addRow("Size", self.e_isc)
        f3.addRow("Offset X mm", self.e_idx)
        f3.addRow("Offset Y mm", self.e_idy)
        f3.addRow("", self.e_flip)
        v.addWidget(g3)
        v.addStretch(1)
        presets = all_presets()
        self.e_preset.addItems(list(presets) + ["Custom"])
        for wdg in (self.e_line1, self.e_line2, self.e_meas):
            wdg.textChanged.connect(self.edited)
        for wdg in (self.e_font, self.e_align, self.e_layout, self.e_style):
            wdg.currentIndexChanged.connect(self.edited)
        for wdg in (self.e_cap, self.e_thick, self.e_w, self.e_len, self.e_t, self.e_r, self.e_depth, self.e_isc,
                    self.e_idx, self.e_idy):
            wdg.valueChanged.connect(self.edited)
        for wdg in (self.e_ears, self.e_holes, self.e_flip):
            wdg.toggled.connect(self.edited)
        self.e_preset.activated.connect(self.preset_picked)
        return w

    def _menus(self):
        m = self.menuBar().addMenu("&File")
        for t, f, k in (("&New", self.new, QKeySequence.New), ("&Open...", self.open, QKeySequence.Open),
                        ("&Save", self.save, QKeySequence.Save), ("Save &as...", self.save_as, QKeySequence.SaveAs)):
            a = QAction(t, self)
            a.setShortcut(k)
            a.triggered.connect(f)
            m.addAction(a)
        m.addSeparator()
        a = QAction("E&xit", self)
        a.triggered.connect(self.close)
        m.addAction(a)
        e = self.menuBar().addMenu("&Batch")
        for t, f, k in (("Add label", self.add_label, "Ctrl+N"), ("Duplicate", self.dup_label, "Ctrl+D"),
                        ("Delete", self.del_label, "Ctrl+Backspace"), ("Duplicate with next size", self.dup_next, "Ctrl+Shift+D"),
                        ("Export packed 3MF", lambda: self.export("packed"), "Ctrl+E")):
            a = QAction(t, self)
            a.setShortcut(k)
            a.triggered.connect(f)
            e.addAction(a)
        v = self.menuBar().addMenu("&View")
        a = QAction("Toggle dark / light theme", self)
        a.setShortcut("Ctrl+T")
        a.triggered.connect(lambda: self.apply_theme("light" if self.theme == "dark" else "dark"))
        v.addAction(a)
        s = self.menuBar().addMenu("&Settings")
        a = QAction("Claude API key...", self)
        a.triggered.connect(self.set_key)
        s.addAction(a)
        a = QAction("Claude model id...", self)
        a.triggered.connect(self.set_model)
        s.addAction(a)
        h = self.menuBar().addMenu("&Help")
        a = QAction("About", self)
        a.triggered.connect(lambda: QMessageBox.information(self, "Label Studio", f"Label Studio {__version__}\nRecessed, reversed bin labels, printed face down."))
        h.addAction(a)

    # ------------------------------------------------------------------ theme
    def apply_theme(self, t):
        self.theme = t
        QApplication.instance().setStyleSheet(DARK if t == "dark" else LIGHT)
        self.p2d.dark = self.p3d.dark = t == "dark"
        self.iconpanel.set_dark(t == "dark")
        self.settings.setValue("theme", t)
        self.p2d.update()
        self.p3d.update()

    # ------------------------------------------------------------------ batch list
    def label(self) -> Label | None:
        return self.batch.labels[self.cur] if 0 <= self.cur < len(self.batch.labels) else None

    def refresh_list(self, select=None):
        self.blist.blockSignals(True)
        self.blist.clear()
        for i, lab in enumerate(self.batch.labels, 1):
            it = QListWidgetItem(f"{i:02d}  {lab.title()}   [{lab.preset}]")
            self.blist.addItem(it)
        self.blist.blockSignals(False)
        if select is not None and select >= 0 and self.batch.labels:
            select = min(select, len(self.batch.labels) - 1)
            self.blist.setCurrentRow(select)
            self.select(select)
        elif not self.batch.labels:
            self.cur = -1
            self.recompose()

    def _rows_moved(self, *_):
        order = []
        # QListWidget moved items; rebuild batch order from the item text index
        for r in range(self.blist.count()):
            order.append(int(self.blist.item(r).text()[:2]) - 1)
        if sorted(order) == list(range(len(self.batch.labels))):
            self.batch.labels = [self.batch.labels[i] for i in order]
            self.refresh_list(select=self.blist.currentRow())

    def select(self, row):
        self.cur = row
        self.load_editor()
        self.recompose()

    def add_label(self):
        lab = Label(line1="New label")
        self.batch.labels.append(lab)
        self.dirty = True
        self.refresh_list(select=len(self.batch.labels) - 1)

    def dup_label(self):
        rows = sorted({i.row() for i in self.blist.selectedIndexes()}) or ([self.cur] if self.cur >= 0 else [])
        for r in rows:
            self.batch.labels.insert(r + 1, copy.deepcopy(self.batch.labels[r]))
        self.dirty = True
        self.refresh_list(select=(rows[-1] + 1) if rows else None)

    def dup_next(self):
        lab = self.label()
        if lab is None:
            return
        self.batch.labels.insert(self.cur + 1, duplicate_next(lab))
        self.dirty = True
        self.refresh_list(select=self.cur + 1)

    def del_label(self):
        rows = sorted({i.row() for i in self.blist.selectedIndexes()}, reverse=True) or ([self.cur] if self.cur >= 0 else [])
        for r in rows:
            del self.batch.labels[r]
        self.dirty = True
        self.refresh_list(select=min(self.cur, len(self.batch.labels) - 1))

    def move_label(self, d):
        r = self.cur
        if 0 <= r + d < len(self.batch.labels) and r >= 0:
            L = self.batch.labels
            L[r], L[r + d] = L[r + d], L[r]
            self.dirty = True
            self.refresh_list(select=r + d)

    def bulk_edit(self):
        rows = sorted({i.row() for i in self.blist.selectedIndexes()})
        if not rows:
            QMessageBox.information(self, "Bulk edit", "Select labels in the batch list first (Ctrl/Shift click).")
            return
        fields = ["line1", "line2", "measurement", "layout", "style", "thicken", "recess_depth", "preset", "font"]
        fld, ok = QInputDialog.getItem(self, "Bulk edit", f"Field to set on {len(rows)} label(s):", fields, 0, False)
        if not ok:
            return
        val, ok = QInputDialog.getText(self, "Bulk edit", f"New value for {fld}\n(layout: {', '.join(LAYOUTS)}; style: {', '.join(STYLES)};\n"
                                       f"preset: {', '.join(all_presets())}; blank clears):")
        if not ok:
            return
        for r in rows:
            lab = self.batch.labels[r]
            try:
                if fld == "preset":
                    lab.apply_preset(val)
                elif fld in ("thicken", "recess_depth"):
                    setattr(lab, fld, float(val) if val else (0.0 if fld == "thicken" else None))
                elif fld in ("style", "font"):
                    setattr(lab, fld, val or None)
                else:
                    setattr(lab, fld, val)
            except Exception as e:
                QMessageBox.warning(self, "Bulk edit", f"{fld}: {e}")
                return
        self.dirty = True
        self.refresh_list(select=self.cur)

    def import_csv(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV (*.csv)")
        if not fn:
            return
        try:
            n0 = len(self.batch.labels)
            import_csv(fn, self.batch, self.lib.lookup)
        except Exception as e:
            QMessageBox.warning(self, "CSV import", str(e))
            return
        self.dirty = True
        self.refresh_list(select=n0)

    # ------------------------------------------------------------------ editor <-> label
    def load_editor(self):
        lab = self.label()
        self._loading = True
        en = lab is not None
        self.right.widget(0).setEnabled(en)
        if lab is None:
            for w in (self.e_line1, self.e_line2, self.e_meas):
                w.clear()
            self.e_icon_name.setText(self._icon_name(None))
            self.iconpanel.show_icon(None)
        else:
            self.e_line1.setText(lab.line1)
            self.e_line2.setText(lab.line2)
            self.e_meas.setText(lab.measurement)
            self.e_font.setCurrentIndex(max(0, self.e_font.findData(lab.font)))
            self.e_align.setCurrentText(lab.text_align)
            self.e_cap.setValue(lab.cap_height or 0)
            self.e_thick.setValue(lab.thicken)
            self.e_preset.setCurrentText(lab.preset if lab.preset in all_presets() else "Custom")
            self.e_w.setValue(lab.width)
            self.e_len.setValue(lab.length)
            self.e_t.setValue(lab.thickness)
            self.e_r.setValue(lab.radius)
            self.e_ears.setChecked(lab.ears)
            self.e_holes.setChecked(lab.holes)
            self.e_layout.setCurrentIndex(max(0, self.e_layout.findData(lab.layout)))
            self.e_style.setCurrentIndex(max(0, self.e_style.findData(lab.style)))
            self.e_depth.setValue(lab.recess_depth or 0)
            ic = lab.icon
            self.e_icon_name.setText(self._icon_name(ic))
            self.e_isc.setValue(ic.scale if ic else 1.0)
            self.e_idx.setValue(ic.dx if ic else 0)
            self.e_idy.setValue(ic.dy if ic else 0)
            self.e_flip.setChecked(bool(ic and ic.flip))
            self.iconpanel.show_icon(ic)
        self._loading = False

    def _icon_name(self, ic):
        if not ic or not ic.id:
            return "none (pick one in the Icons tab)"
        e = self.lib.get(ic.id)
        return e.name if e else ic.id

    def edited(self, *_):
        lab = self.label()
        if lab is None or self._loading:
            return
        lab.line1, lab.line2, lab.measurement = self.e_line1.text(), self.e_line2.text(), self.e_meas.text()
        lab.font = self.e_font.currentData()
        lab.text_align = self.e_align.currentText()
        lab.cap_height = self.e_cap.value() or None
        lab.thicken = self.e_thick.value()
        lab.width, lab.length, lab.thickness, lab.radius = self.e_w.value(), self.e_len.value(), self.e_t.value(), self.e_r.value()
        lab.ears, lab.holes = self.e_ears.isChecked(), self.e_holes.isChecked()
        lab.layout = self.e_layout.currentData()
        lab.style = self.e_style.currentData()
        lab.recess_depth = self.e_depth.value() or None
        if lab.icon:
            lab.icon.scale, lab.icon.dx, lab.icon.dy, lab.icon.flip = (self.e_isc.value(), self.e_idx.value(),
                                                                       self.e_idy.value(), self.e_flip.isChecked())
        pres = all_presets()
        p = pres.get(lab.preset)
        if p and (abs(p.width - lab.width) > 1e-6 or abs(p.length - lab.length) > 1e-6 or abs(p.thickness - lab.thickness) > 1e-6
                  or abs(p.radius - lab.radius) > 1e-6 or p.ears != lab.ears):
            lab.preset = "Custom"
            self._loading = True
            self.e_preset.setCurrentText("Custom")
            self._loading = False
        self.dirty = True
        it = self.blist.item(self.cur)
        if it:
            it.setText(f"{self.cur + 1:02d}  {lab.title()}   [{lab.preset}]")
        self._timer.start()

    def preset_picked(self, _i):
        lab = self.label()
        name = self.e_preset.currentText()
        if lab is None or name == "Custom":
            return
        lab.apply_preset(name)
        self.load_editor()
        self.edited()

    def save_preset(self):
        lab = self.label()
        if lab is None:
            return
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name:")
        if not ok or not name.strip():
            return
        save_user_preset(PR.SizePreset(name.strip(), lab.width, lab.length, lab.thickness, lab.radius, lab.ears, "user"))
        self.e_preset.clear()
        self.e_preset.addItems(list(all_presets()) + ["Custom"])
        lab.preset = name.strip()
        self.load_editor()

    def icon_chosen(self, ref: IconRef | None):
        lab = self.label()
        if lab is None:
            return
        if ref is not None and lab.icon is not None:
            ref.scale, ref.dx, ref.dy, ref.flip = lab.icon.scale, lab.icon.dx, lab.icon.dy, lab.icon.flip
        lab.icon = ref
        if ref is None and lab.layout not in ("text-only",):
            pass
        self.e_icon_name.setText(self._icon_name(ref))
        self.dirty = True
        self._timer.start()
        it = self.blist.item(self.cur)
        if it:
            it.setText(f"{self.cur + 1:02d}  {lab.title()}   [{lab.preset}]")

    def accept_suggestion(self, s: D.Suggestion):
        lab = self.label()
        if lab is None:
            self.add_label()
            lab = self.label()
        lab.icon = s.icon
        if s.line1 and not lab.line1:
            lab.line1 = s.line1
        if s.measurement and not lab.measurement:
            lab.measurement = s.measurement
        self.load_editor()
        self.edited()

    # ------------------------------------------------------------------ batch settings
    def _load_batch_widgets(self):
        self._loading = True
        b = self.batch
        self.b_style.setCurrentIndex(max(0, self.b_style.findData(b.style)))
        self.b_depth.setValue(b.recess_depth)
        self.b_layer.setValue(b.layer_height)
        self.b_font.setCurrentIndex(max(0, self.b_font.findData(b.font)))
        self.b_bed.setText(f"{b.bed_w:g} x {b.bed_h:g}, {b.spacing:g}")
        for btn, col in ((self.b_base, b.base_color), (self.b_content, b.content_color)):
            btn.setText(col)
            btn.setStyleSheet(f"background:{col}; color:{'#000' if QColor(col).lightness() > 128 else '#fff'};")
        self._loading = False

    def batch_changed(self, *_):
        if self._loading:
            return
        b = self.batch
        b.style = self.b_style.currentData()
        b.recess_depth = self.b_depth.value()
        b.layer_height = self.b_layer.value()
        b.font = self.b_font.currentData()
        try:
            t = self.b_bed.text().replace(",", " ").replace("x", " ").split()
            b.bed_w, b.bed_h, b.spacing = float(t[0]), float(t[1]), float(t[2])
        except Exception:
            pass
        self.dirty = True
        self._timer.start()

    def pick_color(self, attr, btn):
        c = QColorDialog.getColor(QColor(getattr(self.batch, attr)), self, "Colour")
        if c.isValid():
            setattr(self.batch, attr, c.name())
            self._load_batch_widgets()
            self._timer.start()

    # ------------------------------------------------------------------ preview
    def set_view(self, i):
        self.p2d.view = "reading" if i == 0 else "print"
        self.stack.setCurrentIndex(1 if i == 2 else 0)
        self.recompose()

    def recompose(self):
        lab = self.label()
        if lab is None:
            self.comp = None
            self.p2d.set_comp(None, self.batch)
            self.p3d.set_solids(None, self.batch)
            self.fix_thicken.setEnabled(False)
            self.fix_condensed.setEnabled(False)
            self.warn.setPlainText("")
            self.status.setText("")
            return
        try:
            self.comp = compose(lab, self.batch, self.lib)
        except Exception:
            self.warn.setPlainText(traceback.format_exc())
            return
        c = self.comp
        self.p2d.set_comp(c, self.batch)
        if self.stack.currentIndex() == 1:
            try:
                self.p3d.set_solids(build_solids(c), self.batch)
            except Exception as e:
                self.warn.setPlainText(f"3D preview failed: {e}")
        z1 = c.depth
        self.status.setText(f"{lab.length:g} x {lab.width:g} x {lab.thickness:g} mm   style {c.style}   recess {c.depth:g} mm   font {FONTS[c.font][1]}")
        lines = [("ERROR: " if i.severity == "error" else "warn: ") + i.message for i in c.issues]
        lines += [f"line {k + 1}: cap {t['cap']:g} mm" for k, t in enumerate(c.text_lines)]
        if c.style == "filled":
            lines.append(f"Colour change: content colour for layers 0 - {c.depth:g} mm, base colour above.")
        self.warn.setPlainText("\n".join(lines))
        self.fix_thicken.setEnabled(any(i.fix == "thicken" for i in c.issues))
        self.fix_condensed.setEnabled(any(i.fix == "condensed" for i in c.issues))

    def do_thicken(self):
        lab = self.label()
        if lab:
            lab.thicken = round(lab.thicken + 0.1, 3)
            self.e_thick.setValue(lab.thicken)

    def do_condensed(self):
        lab = self.label()
        if lab:
            lab.font = CONDENSED_FONT
            self.e_font.setCurrentIndex(self.e_font.findData(CONDENSED_FONT))

    # ------------------------------------------------------------------ files
    def new(self):
        """Start fresh: empty batch, default settings, no project file. Saved files are not touched."""
        if (self.batch.labels or self.dirty) and not self._confirm_fresh():
            return
        self.batch, self.project = Batch(), None
        self._load_batch_widgets()
        self.refresh_list()
        self.load_editor()
        self.dirty = False
        self.setWindowTitle("Label Studio")
        self.exp_msg.setText("")

    def _confirm_fresh(self):
        n = len(self.batch.labels)
        msg = f"Remove all {n} label(s) and restore the default batch settings?"
        unsaved = self.dirty or self.project is None
        msg += "\nUnsaved changes will be lost." if unsaved else f"\n{self.project.name} stays on disk as it is."
        return QMessageBox.question(self, "Start fresh", msg, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def open(self):
        if not self._confirm():
            return
        fn, _ = QFileDialog.getOpenFileName(self, "Open project", "", "Label Studio project (*.json)")
        if fn:
            self.load_project(Path(fn))

    def load_project(self, p: Path):
        try:
            self.batch = Batch.load(p)
        except Exception as e:
            QMessageBox.warning(self, "Open", str(e))
            return
        self.project = p
        self._load_batch_widgets()
        self.refresh_list(select=0)
        self.dirty = False
        self.setWindowTitle(f"Label Studio - {p.name}")

    def save(self):
        if self.project is None:
            return self.save_as()
        self.batch.save(self.project)
        self.dirty = False
        self.exp_msg.setText(f"Saved {self.project.name}")

    def save_as(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Save project", f"{self.batch.name}.json", "Label Studio project (*.json)")
        if fn:
            self.project = Path(fn)
            self.save()
            self.setWindowTitle(f"Label Studio - {self.project.name}")

    def _confirm(self):
        if not self.dirty:
            return True
        r = QMessageBox.question(self, "Unsaved changes", "Discard unsaved changes?")
        return r == QMessageBox.Yes

    def closeEvent(self, e):
        e.accept() if self._confirm() else e.ignore()

    # ------------------------------------------------------------------ export
    def _outdir(self):
        d = QFileDialog.getExistingDirectory(self, "Export folder", str(self.settings.value("outdir", str(Path.home()))))
        if d:
            self.settings.setValue("outdir", d)
        return d

    def _run_export(self, fn):
        try:
            r = fn()
        except E.ExportError as e:
            QMessageBox.critical(self, "Export FAILED", str(e))
            self.exp_msg.setText("export failed")
            return None
        except Exception:
            QMessageBox.critical(self, "Export error", traceback.format_exc())
            return None
        return r

    def export(self, mode):
        d = self._outdir()
        if not d:
            return
        r = self._run_export(lambda: E.export_batch(self.batch, Path(d), mode=mode, stl=False, sheet=True, library=self.lib))
        if r:
            self.exp_msg.setText(f"Exported and verified {len(r['log'])} label(s) -> {d}")
            QMessageBox.information(self, "Exported", "\n".join(r["log"][:30]) + "\n\nEvery file was reloaded and checked (watertight, size, volume, body count).")

    def export_stl(self):
        d = self._outdir()
        if not d:
            return

        def go():
            items = E.prepare(self.batch, self.lib)
            for it in items:
                E.write_stl(Path(d), it)
            return items
        r = self._run_export(go)
        if r:
            self.exp_msg.setText(f"STL pairs written and re-read OK -> {d}")

    def export_sheet(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Preview sheet", f"{self.batch.name}_preview.png", "PNG (*.png);;PDF (*.pdf)")
        if not fn:
            return

        def go():
            items = E.prepare(self.batch, self.lib)
            E.preview_sheet(items, self.batch, Path(fn))
            return items
        if self._run_export(go):
            self.exp_msg.setText(f"Saved {fn}")

    # ------------------------------------------------------------------ settings
    def set_key(self):
        key, ok = QInputDialog.getText(self, "Claude API key", "Stored in the OS keychain (never in a project file or the repo).\n"
                                       "Leave blank to keep the current key:", QLineEdit.Password)
        if ok and key.strip():
            try:
                D.set_api_key(key.strip())
                QMessageBox.information(self, "Saved", "Key stored in the OS keychain.")
            except Exception as e:
                QMessageBox.warning(self, "Keychain", str(e))

    def set_model(self):
        cur = self.settings.value("claude_model", D.DEFAULT_MODEL)
        m, ok = QInputDialog.getText(self, "Claude model", "Model id:", text=cur)
        if ok and m.strip():
            self.settings.setValue("claude_model", m.strip())
            D.DEFAULT_MODEL = m.strip()
