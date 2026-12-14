"""Entry point: python -m labelstudio [project.json] [--sample] [--screenshot out.png]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="labelstudio")
    ap.add_argument("project", nargs="?", help="project JSON to open")
    ap.add_argument("--sample", action="store_true", help="open with the sample batch")
    ap.add_argument("--screenshot", help="render the main window to this PNG and exit")
    ap.add_argument("--view", choices=["reading", "print", "3d"], default="reading")
    ap.add_argument("--tab", choices=["label", "icons"], default="label")
    ap.add_argument("--theme", choices=["dark", "light"])
    a = ap.parse_args(argv)

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from .model import Batch
    from .ui.mainwindow import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("LabelStudio")
    batch = None
    if a.sample:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        from sample_batch import build
        batch = build()
        for lab in batch.labels:
            lab.thicken = 0.1
    w = MainWindow(batch)
    if a.project:
        w.load_project(Path(a.project))
    if a.theme:
        w.apply_theme(a.theme)
    w.show()
    if a.screenshot:
        w.view_combo.setCurrentIndex({"reading": 0, "print": 1, "3d": 2}[a.view])
        w.blist.setCurrentRow(0 if a.view != "3d" else 5)

        w.right.setCurrentIndex(1 if a.tab == "icons" else 0)

        def shot():
            w.recompose()
            w.grab().save(a.screenshot)
            print("saved", a.screenshot)
            app.quit()
        QTimer.singleShot(1200, shot)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
