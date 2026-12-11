#!/usr/bin/env python3
"""Entry point for Resolve Free Suite."""

from __future__ import annotations

import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "src"
if SOURCE.is_dir() and str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from resolve_suite.app import main

if __name__ == "__main__":
    raise SystemExit(main())
