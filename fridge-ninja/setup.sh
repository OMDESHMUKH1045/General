#!/usr/bin/env bash
# Rebuild the toolchain in a fresh container. Run from the repository root.
set -euo pipefail
command -v ffmpeg >/dev/null || { echo "ffmpeg missing: sudo apt install ffmpeg"; exit 1; }
SKILL=.claude/skills/2d-animation
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r "$SKILL/requirements.txt" kokoro-onnx soundfile
mkdir -p ~/.cache/kokoro
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -s ~/.cache/kokoro/$f ] || { curl -fL -o ~/.cache/kokoro/$f.part \
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f" && mv ~/.cache/kokoro/$f.part ~/.cache/kokoro/$f; }
done
.venv/bin/python "$SKILL/scripts/doctor.py"
