#!/usr/bin/env bash
# One-time install. Needs Node 20+, Python 3.10-3.13, FFmpeg and the Inter font on the machine.
set -euo pipefail
cd "$(dirname "$0")"
for t in node python3 ffmpeg; do command -v $t >/dev/null || { echo "Missing: $t"; exit 1; }; done
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -q demucs soundfile uroman numpy
node -e "require('playwright')" 2>/dev/null || { npm install --no-save playwright && npx playwright install chromium; }
.venv/bin/python -c "import torch, torchaudio, demucs, soundfile, uroman; print('Ready')"
