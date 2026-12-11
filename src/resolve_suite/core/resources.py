"""Locate assets bundled into the frozen app (or the dev checkout)."""

from __future__ import annotations

import sys
from pathlib import Path


def bundled_asset(*parts: str) -> Path | None:
    """Return a bundled resource path, or None when it is not present.

    In a PyInstaller build resources live under ``sys._MEIPASS``. In a source
    checkout the optional ``assets/`` folder beside ``src/`` is checked too.
    """
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base).joinpath(*parts)
        if candidate.exists():
            return candidate
    dev_root = Path(__file__).resolve().parents[3] / "assets"
    candidate = dev_root.joinpath(*parts)
    return candidate if candidate.exists() else None
