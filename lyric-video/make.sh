#!/usr/bin/env bash
# ./make.sh song.mp3 lyrics.txt "Title" "Artist" [pink|red|violet|blue|green] [cover.jpg] [--vertical] [--stills]
set -euo pipefail
stills=; vertical=; args=()
for a in "$@"; do
  case "$a" in --stills) stills=--stills;; --vertical) vertical=-vertical;; *) args+=("$a");; esac
done
set -- "${args[@]}"
[ $# -ge 4 ] || { sed -n 2p "$0"; exit 1; }
here="$(cd "$(dirname "$0")" && pwd)"
theme="${5:-pink}"
case "$theme" in pink|red|violet|blue|green) ;; *) echo "Unknown style: $theme"; exit 1;; esac
# Timing is cached per song + lyrics, so changing the style only re-renders.
id="$(cat "$1" "$2" | sha1sum | cut -c1-10)"
work="$here/work/$id"; mkdir -p "$work" "$here/out"
[ -f "$work/words.json" ] || "$here/.venv/bin/python" "$here/align.py" "$1" "$2" "$work/words.json" "$work"
meta="$(python3 -c 'import json,sys; print(json.dumps(dict(zip(["title","artist","theme","cover","vertical"],sys.argv[1:]))))' "$3" "$4" "$theme" "${6:-}" "$vertical")"
slug="$(basename "${1%.*}")"
node "$here/render.mjs" "$work/words.json" "$1" "$here/out/$slug-$theme$vertical.mp4" "$meta" $stills
