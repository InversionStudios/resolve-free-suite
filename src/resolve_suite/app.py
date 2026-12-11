"""QApplication bootstrap."""

from __future__ import annotations

import os
import sys

from PyQt6.QtWidgets import QApplication

from resolve_suite import __version__
from resolve_suite.ui.main_window import MainWindow
from resolve_suite.ui.theme import APP_QSS


def _self_check() -> int:
    import opentimelineio as otio

    from resolve_suite.core.ffmpeg import tool_status
    from resolve_suite.core.resources import bundled_asset
    from resolve_suite.core.silence import auto_editor_path

    tools = tool_status()
    print("adapters:", ", ".join(otio.adapters.available_adapter_names()))
    print("ffmpeg:", tools["ffmpeg"] or "not found")
    print("ffprobe:", tools["ffprobe"] or "not found")
    print("auto-editor:", auto_editor_path() or "not found")
    whisper = bundled_asset("whisper-base")
    print("whisper-base:", whisper or "not bundled")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if "--version" in args:
        print(f"Resolve Free Suite {__version__}")
        return 0
    if "--self-check" in args:
        return _self_check()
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
