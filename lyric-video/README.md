# Lyric video maker

Makes a 1920x1080 or 1080x1920 lyric video: a tilted Spotify-style card where each word lights up as it is sung.

    ./setup.sh     # once
    ./make.sh song.mp3 lyrics.txt "Title" "Artist" pink cover.jpg --stills   # preview 3 frames
    ./make.sh song.mp3 lyrics.txt "Title" "Artist" pink cover.jpg            # render out/<song>-pink.mp4

- **Lyrics:** one line per row, exactly as sung, including every repeat. A missing repeat throws the timing off.
- **Style:** `pink`, `red`, `violet`, `blue` or `green`. Timing is cached, so a new style only re-renders.
- **Shape:** 16:9 by default; add `--vertical` for 9:16 Reels, Shorts or TikTok.
- **Clip:** 30-60 seconds works best: `ffmpeg -ss 5.5 -i full.mp3 -map 0:a -t 48 clip.mp3`

`align.py` isolates the vocals (Demucs) and times each word (torchaudio MMS_FA). `card.html` draws the card, and
`render.mjs` captures it with Chromium and FFmpeg. To nudge a word, edit `work/<id>/words.json` and render again.

The MMS_FA model weights are licensed for non-commercial use (CC-BY-NC 4.0). Use songs you have permission for.
