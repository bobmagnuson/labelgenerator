import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def test_main_window_smoke(tmp_path):
    from PySide6.QtWidgets import QApplication
    from labelstudio.ui.mainwindow import MainWindow
    from sample_batch import build
    app = QApplication.instance() or QApplication([])
    w = MainWindow(build())
    w.show()
    assert w.blist.count() == 13
    w.select(2)
    assert w.comp is not None and not w.comp.content.is_empty
    w.view_combo.setCurrentIndex(2)           # 3D
    w.view_combo.setCurrentIndex(1)           # print view
    w.add_label()
    w.dup_next()
    assert w.blist.count() == 15
    p = tmp_path / "shot.png"
    assert w.grab().save(str(p)) and p.stat().st_size > 5000
    # Start fresh: "No" keeps everything, "Yes" gives an empty batch with default settings
    w.batch.style, w.project = "open", tmp_path / "old.json"
    w._confirm_fresh = lambda: False
    w.fresh_btn.click()
    assert w.blist.count() == 15 and w.batch.style == "open"
    w._confirm_fresh = lambda: True
    w.fresh_btn.click()
    assert w.blist.count() == 0 and w.batch.labels == [] and w.batch.style == "filled"
    assert w.project is None and not w.dirty and w.comp is None
    assert w.e_line1.text() == "" and not w.right.widget(0).isEnabled()
    w.add_label()
    assert w.blist.count() == 1 and w.right.widget(0).isEnabled()
    w.dirty = False
    w.close()
