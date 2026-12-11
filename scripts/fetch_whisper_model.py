#!/usr/bin/env python3
"""Download the faster-whisper base model so it can be bundled offline."""

from __future__ import annotations

from pathlib import Path

from huggingface_hub import snapshot_download

TARGET = Path("build/bundled/whisper-base")


def main() -> int:
    if (TARGET / "model.bin").exists():
        print(f"bundled Whisper model already present: {TARGET}")
        return 0
    TARGET.mkdir(parents=True, exist_ok=True)
    snapshot_download("Systran/faster-whisper-base", local_dir=TARGET)
    print(f"downloaded Whisper base model to {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
