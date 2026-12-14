"""Icon browser: search, categories, parametric controls, SVG import, describe-an-icon."""
from __future__ import annotations

import copy

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget)

from ..icons import describe as D
from ..icons.library import FAMILIES, get_library
from ..icons.svgio import SvgError, import_svg
from ..model import IconRef
from .widgets import render_geom_icon


class IconPanel(QWidget):
    iconChosen = Signal(object)          # IconRef
    suggestion = Signal(object)          # Suggestion accepted: has .icon / .svg_geom / line1 / measurement

    def __init__(self):
        super().__init__()
        self.lib = get_library()
        self.current: IconRef | None = None
        self._last: D.Suggestion | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search icons: hex bolt, cap screw, JST, 608...")
        self.search.setClearButtonEnabled(True)
        self.cat = QComboBox()
        self.cat.addItem("All categories")
        self.cat.addItems(self.lib.categories())
        row.addWidget(self.search, 1)
        row.addWidget(self.cat)
        lay.addLayout(row)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(QSize(48, 48))
        self.list.setGridSize(QSize(62, 62))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setMovement(QListWidget.Static)
        self.list.setUniformItemSizes(True)
        lay.addWidget(self.list, 1)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        # parameters
        self.pbox = QGroupBox("Parameters")
        self.pform = QFormLayout(self.pbox)
        lay.addWidget(self.pbox)
        self.pwidgets: dict = {}
        b = QHBoxLayout()
        self.none_btn = QPushButton("No icon")
        self.import_btn = QPushButton("Import SVG...")
        self.save_btn = QPushButton("Save icon as...")
        for w in (self.none_btn, self.import_btn, self.save_btn):
            b.addWidget(w)
        lay.addLayout(b)
        # describe
        d = QGroupBox("Describe it, get an icon")
        dl = QVBoxLayout(d)
        self.desc = QLineEdit()
        self.desc.setPlaceholderText('e.g. "I need a label for a 5mm flange coupler"')
        dl.addWidget(self.desc)
        r2 = QHBoxLayout()
        self.go_btn = QPushButton("Find")
        self.claude_btn = QPushButton("Ask Claude")
        self.regen_btn = QPushButton("Regenerate")
        self.accept_btn = QPushButton("Accept")
        for w in (self.go_btn, self.claude_btn, self.regen_btn, self.accept_btn):
            r2.addWidget(w)
        dl.addLayout(r2)
        r3 = QHBoxLayout()
        self.refine = QLineEdit()
        self.refine.setPlaceholderText('Refine: "make the flange wider"')
        self.refine_btn = QPushButton("Refine")
        r3.addWidget(self.refine, 1)
        r3.addWidget(self.refine_btn)
        dl.addLayout(r3)
        self.dnote = QLabel("")
        self.dnote.setWordWrap(True)
        self.dprev = QLabel()
        self.dprev.setFixedSize(72, 72)
        pr = QHBoxLayout()
        pr.addWidget(self.dprev)
        pr.addWidget(self.dnote, 1)
        dl.addLayout(pr)
        lay.addWidget(d)
        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self.refill)
        self.search.textChanged.connect(lambda _: self._timer.start())
        self.cat.currentIndexChanged.connect(lambda _: self.refill())
        self.list.currentItemChanged.connect(self._picked)
        self.none_btn.clicked.connect(lambda: self.iconChosen.emit(None))
        self.import_btn.clicked.connect(self.import_svg)
        self.save_btn.clicked.connect(self.save_as)
        self.go_btn.clicked.connect(lambda: self.describe(False))
        self.desc.returnPressed.connect(lambda: self.describe(False))
        self.claude_btn.clicked.connect(lambda: self.describe(True))
        self.regen_btn.clicked.connect(lambda: self.describe(True))
        self.refine_btn.clicked.connect(self.do_refine)
        self.accept_btn.clicked.connect(self.accept)
        self.refill()
        self._build_params(None)

    # ---- list ----
    def refill(self):
        cat = None if self.cat.currentIndex() <= 0 else self.cat.currentText()
        hits = self.lib.search(self.search.text(), cat)
        self.list.blockSignals(True)
        self.list.clear()
        for e in hits[:400]:
            it = QListWidgetItem(render_geom_icon(self._geom(e), 48, "#222" if not getattr(self, "dark", True) else "#ddd"), "")
            it.setToolTip(f"{e.name}\n{e.id}")
            it.setData(Qt.UserRole, e.id)
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.info.setText(f"{len(hits)} icon(s)" + (" (showing 400)" if len(hits) > 400 else ""))

    def _geom(self, e):
        return self.lib.geometry(IconRef(e.id, dict(e.params)))

    def set_dark(self, dark):
        self.dark = dark
        self.refill()

    def _picked(self, cur, _prev):
        if cur is None:
            return
        e = self.lib.get(cur.data(Qt.UserRole))
        ref = IconRef(e.id, dict(e.params))
        self.info.setText(f"{e.name}  [{e.category}]  source: {e.source}")
        self._build_params(ref)
        self.iconChosen.emit(ref)

    # ---- parameters of the current icon ----
    def show_icon(self, ref: IconRef | None):
        self.current = ref
        self._build_params(ref)

    def _build_params(self, ref):
        while self.pform.rowCount():
            self.pform.removeRow(0)
        self.pwidgets = {}
        self.current = ref
        e = self.lib.get(ref.id) if ref and ref.id else None
        if e is None or not e.family:
            self.pbox.setVisible(False)
            return
        self.pbox.setVisible(True)
        fam = FAMILIES[e.family]
        vals = {**fam.defaults(), **e.params, **ref.params}
        for k, spec in fam.params.items():
            if spec["type"] == "choice":
                w = QComboBox()
                w.addItems([str(c) for c in spec["choices"]])
                w.setCurrentText(str(vals[k]))
                w.currentTextChanged.connect(lambda _=None: self._param_changed())
            elif spec["type"] == "int":
                w = QSpinBox()
                w.setRange(int(spec["min"]), int(spec["max"]))
                w.setValue(int(vals[k]))
                w.valueChanged.connect(lambda _=None: self._param_changed())
            elif spec["type"] == "float":
                w = QDoubleSpinBox()
                w.setRange(spec["min"], spec["max"])
                w.setValue(float(vals[k]))
                w.valueChanged.connect(lambda _=None: self._param_changed())
            else:
                w = QCheckBox()
                w.setChecked(bool(vals[k]))
                w.toggled.connect(lambda _=None: self._param_changed())
            self.pwidgets[k] = w
            self.pform.addRow(k.replace("_", " ").capitalize(), w)

    def _param_changed(self):
        if self.current is None:
            return
        p = {}
        for k, w in self.pwidgets.items():
            if isinstance(w, QComboBox):
                p[k] = w.currentText()
            elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                p[k] = w.value()
            else:
                p[k] = w.isChecked()
        ref = copy.deepcopy(self.current)
        ref.params = p
        self.current = ref
        self.iconChosen.emit(ref)

    # ---- import / save ----
    def import_svg(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Import SVG", "", "SVG (*.svg)")
        if not fn:
            return
        try:
            g, rep = import_svg(open(fn, encoding="utf8", errors="replace").read())
        except SvgError as e:
            QMessageBox.warning(self, "SVG rejected", str(e))
            return
        name, ok = QInputDialog.getText(self, "Save to My icons", f"Name for this icon\n({rep['message']}):",
                                        text=fn.replace("\\", "/").rsplit("/", 1)[-1][:-4])
        if not ok or not name.strip():
            return
        e = self.lib.save_user_icon(name.strip(), g, source=f"imported {fn.replace(chr(92), '/').rsplit('/', 1)[-1]}")
        self._after_user_icon(e)

    def save_as(self):
        if self.current is None or not self.current.id:
            return
        name, ok = QInputDialog.getText(self, "Save icon as", "Name:")
        if not ok or not name.strip():
            return
        g = self.lib.geometry(self.current)
        e = self.lib.save_user_icon(name.strip(), g, source=f"saved from {self.current.id} {self.current.params}")
        self._after_user_icon(e)

    def _after_user_icon(self, e):
        if self.cat.findText("My icons") < 0:
            self.cat.addItem("My icons")
        self.refill()
        self.iconChosen.emit(IconRef(e.id, {}))

    # ---- describe ----
    def describe(self, claude: bool):
        text = self.desc.text().strip()
        if not text:
            return
        self._set_sug(D.describe(text, use_claude=claude, lib=self.lib))

    def do_refine(self):
        r = self.refine.text().strip()
        if not r or self._last is None:
            return
        try:
            s = D.ask_claude(self.desc.text().strip(), self.lib, previous=self._last, refine=r)
            self._set_sug(s)
        except Exception as e:
            self.dnote.setText(f"Refine needs Claude and a key: {e}")

    def _set_sug(self, s: D.Suggestion):
        self._last = s
        g = s.svg_geom if s.svg_geom is not None else (self.lib.geometry(s.icon) if s.icon else None)
        if g is not None:
            self.dprev.setPixmap(render_geom_icon(g, 72, "#222" if not getattr(self, "dark", True) else "#ddd").pixmap(72, 72))
        else:
            self.dprev.clear()
        sug = ""
        if s.line1 or s.measurement:
            sug = f"Suggested text: '{s.line1}' / '{s.measurement}'. "
        self.dnote.setText(sug + " ".join(s.notes) if (sug or s.notes) else "")

    def accept(self):
        s = self._last
        if s is None:
            return
        if s.svg_geom is not None:
            name, ok = QInputDialog.getText(self, "Save to My icons", "Name:", text=s.line1 or "generated icon")
            if not ok:
                return
            e = self.lib.save_user_icon(name.strip() or "generated", s.svg_geom, source="generated by Claude")
            s.icon = IconRef(e.id, {})
            if self.cat.findText("My icons") < 0:
                self.cat.addItem("My icons")
            self.refill()
        if s.icon is not None:
            self.suggestion.emit(s)
