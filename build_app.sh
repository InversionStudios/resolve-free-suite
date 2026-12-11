#!/usr/bin/env bash
# Build a fully self-contained, double-clickable Resolve Free Suite.app.
set -euo pipefail
cd "$(dirname "$0")"

APP_NAME="Resolve Free Suite"
BUNDLE_ID="com.inversionstudios.resolvefreesuite"

echo "==> Syncing the uv environment"
uv sync

echo "==> Locating native tools"
FFMPEG="$(uv run python -c 'from resolve_suite.core.ffmpeg import ffmpeg_path; print(ffmpeg_path() or "")')"
FFPROBE="$(uv run python -c 'from resolve_suite.core.ffmpeg import ffprobe_path; print(ffprobe_path() or "")')"
AUTO_EDITOR="$(uv run python -c 'import shutil; print(shutil.which("auto-editor") or "")')"
for tool in "$FFMPEG" "$FFPROBE" "$AUTO_EDITOR"; do
  if [[ -z "$tool" ]]; then
    echo "error: a required native tool was not found" >&2
    exit 1
  fi
done
echo "    ffmpeg:      $FFMPEG"
echo "    ffprobe:     $FFPROBE"
echo "    auto-editor: $AUTO_EDITOR"

echo "==> Staging ffmpeg/ffprobe with their libraries"
uv run python scripts/bundle_native_tools.py \
  --output build/native/ffmpeg \
  --ffmpeg "$FFMPEG" \
  --ffprobe "$FFPROBE"

echo "==> Fetching the bundled Whisper model"
uv run python scripts/fetch_whisper_model.py

BINARY_ARGS=(--add-binary "$AUTO_EDITOR:bin")
for tool in build/native/ffmpeg/bin/ffmpeg build/native/ffmpeg/bin/ffprobe; do
  BINARY_ARGS+=(--add-binary "$tool:bin")
done
for library in build/native/ffmpeg/bin/lib/*.dylib; do
  BINARY_ARGS+=(--add-binary "$library:bin/lib")
done

echo "==> Building ${APP_NAME}.app"
uv run pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "${APP_NAME}" \
  --osx-bundle-identifier "${BUNDLE_ID}" \
  --paths src \
  --add-data "build/bundled/whisper-base:whisper-base" \
  "${BINARY_ARGS[@]}" \
  --collect-all davinci_auto_marker \
  --collect-all opentimelineio \
  --collect-all otio_fcp_adapter \
  --collect-all otio_fcpx_xml_adapter \
  --collect-all otio_cmx3600_adapter \
  --copy-metadata otio-fcp-adapter \
  --copy-metadata otio-fcpx-xml-adapter \
  --copy-metadata otio-cmx3600-adapter \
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

chmod +x "dist/${APP_NAME}.app/Contents/Frameworks/bin/auto-editor" 2>/dev/null || true
chmod +x "dist/${APP_NAME}.app/Contents/Frameworks/bin/ffmpeg" 2>/dev/null || true
chmod +x "dist/${APP_NAME}.app/Contents/Frameworks/bin/ffprobe" 2>/dev/null || true

echo
echo "==> Built dist/${APP_NAME}.app"
echo "    Open it with: open \"dist/${APP_NAME}.app\""
