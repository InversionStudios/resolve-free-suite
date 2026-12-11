"""QApplication bootstrap."""

from __future__ import annotations

import os
import sys

from PyQt6.QtWidgets import QApplication

from resolve_suite import __version__
from resolve_suite.ui.main_window import MainWindow
from resolve_suite.ui.theme import APP_QSS


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if "--version" in args:
        print(f"Resolve Free Suite {__version__}")
        return 0
    smoke = "--smoke-test" in args
    if smoke:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    app = QApplication(args)
    app.setApplicationName("Resolve Free Suite")
    app.setApplicationDisplayName("Resolve Free Suite")
    app.setOrganizationName("Inversion Studios")
    app.setOrganizationDomain("inversionstudios.com")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)

    window = MainWindow()
    window.show()
    if smoke:
        app.processEvents()
        window.close()
        app.processEvents()
        print("SMOKE TEST OK")
        return 0
    return app.exec()
