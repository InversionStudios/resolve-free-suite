#!/usr/bin/env bash
# Build a double-clickable Resolve Free Suite.app with PyInstaller.
set -euo pipefail
cd "$(dirname "$0")"

APP_NAME="Resolve Free Suite"
BUNDLE_ID="com.inversionstudios.resolvefreesuite"

echo "==> Syncing the uv environment"
uv sync

echo "==> Locating the auto-editor binary"
AUTO_EDITOR="$(uv run python -c 'import shutil; print(shutil.which("auto-editor") or "")')"
if [[ -z "${AUTO_EDITOR}" ]]; then
  echo "error: auto-editor was not found in the uv environment" >&2
  exit 1
fi
echo "    ${AUTO_EDITOR}"

echo "==> Building ${APP_NAME}.app"
uv run pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "${APP_NAME}" \
  --osx-bundle-identifier "${BUNDLE_ID}" \
  --paths src \
  --add-binary "${AUTO_EDITOR}:bin" \
  --collect-all davinci_auto_marker \
  --collect-all opentimelineio \
  --collect-all librosa \
  --collect-all soundfile \
  --collect-all soxr \
  --collect-all lazy_loader \
  --collect-all pooch \
  --collect-all numba \
  --collect-all llvmlite \
  --collect-all faster_whisper \
  --collect-all ctranslate2 \
  --collect-all tokenizers \
  --collect-all av \
  --collect-all onnxruntime \
  --collect-all huggingface_hub \
  --hidden-import hf_xet \
  --hidden-import sklearn \
  --hidden-import soundfile \
  main.py

# PyInstaller preserves the executable bit for --add-binary, but be explicit.
chmod +x "dist/${APP_NAME}.app/Contents/Frameworks/bin/auto-editor" 2>/dev/null || true

echo
echo "==> Built dist/${APP_NAME}.app"
echo "    Open it with: open \"dist/${APP_NAME}.app\""
