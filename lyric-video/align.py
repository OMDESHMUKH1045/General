"""Time every lyric word to the voice: Demucs isolates vocals, MMS_FA force-aligns the words.

usage: align.py song.mp3 lyrics.txt words.json workdir
"""
import json, re, subprocess, sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio.functional as F
from torchaudio.pipelines import MMS_FA as bundle

LEAD = 0.06  # detected onsets run slightly late; measured on a track with known timing
SR = bundle.sample_rate  # 16 kHz
WIN, PAD = 30 * SR, 2 * SR  # windowed inference keeps memory flat on full songs


def emissions(wave, model):
    """Log-probs for the whole track, computed in padded windows and stitched."""
    hop, out, n = 320, [], wave.shape[1]
    for start in range(0, n, WIN):
        a, b = max(0, start - PAD), min(n, start + WIN + PAD)
        chunk = wave[:, a:b]
        if chunk.shape[1] < SR:
            chunk = torch.nn.functional.pad(chunk, (0, SR - chunk.shape[1]))
        with torch.inference_mode():
            e, _ = model(chunk)
        skip = (start - a) // hop
        keep = (min(n, start + WIN) - start) // hop
        out.append(e[0, skip:skip + keep])
    return torch.cat(out)


def main(song, lyrics, out, work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    mix = work / "mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", song, "-ac", "2", "-ar", "44100", str(mix)], check=True)
    print("Isolating vocals...", flush=True)
    subprocess.run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs",
                    "-o", str(work), str(mix)], check=True)
    vocals = work / "vocals16k.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(work / "htdemucs/mix/vocals.wav"),
                    "-ac", "1", "-ar", str(SR), str(vocals)], check=True)

    lines = [l.split() for l in Path(lyrics).read_text(encoding="utf-8").splitlines()
             if l.strip() and not re.fullmatch(r"\s*\[.*\]\s*", l)]  # drop [Chorus] tags
    if not lines:
        sys.exit("lyrics file is empty")
    flat = [w for l in lines for w in l]
    if any(ord(c) > 0x24F for w in flat for c in w):  # Devanagari, Gurmukhi, Urdu...
        import uroman
        u = uroman.Uroman()
        roman = [u.romanize_string(w) for w in flat]
    else:
        roman = flat
    vocab = bundle.get_dict(star=None)
    tokens = [[vocab[c] for c in re.sub(r"[^a-z']", "", w.lower().replace("’", "'"))] for w in roman]

    print("Aligning words...", flush=True)
    data, _ = sf.read(vocals, dtype="float32")
    wave = torch.from_numpy(data)[None]
    em = emissions(wave, bundle.get_model(with_star=False).eval())
    ids = [t for w in tokens for t in w]
    if len(ids) >= em.shape[0]:
        sys.exit("Lyrics are too long for this clip. Paste only the part that is sung in it.")
    path, scores = F.forced_align(em[None], torch.tensor([ids]), blank=0)
    spans = F.merge_tokens(path[0], scores[0].exp())
    sec = wave.shape[1] / em.shape[0] / SR

    timed, i, last = [], 0, 0.0
    for word, tok in zip(flat, tokens):
        if tok:
            s = spans[i:i + len(tok)]
            i += len(tok)
            start, last = s[0].start * sec, s[-1].end * sec
            score = float(np.mean([x.score for x in s]))
        else:  # digits or symbols only: no letters to align
            start, score = last, 0.0
        timed.append({"text": word, "start": round(start, 3), "end": round(last, 3), "score": round(score, 2)})
    # Singers hold vowels past the last detected letter, so let a word run on toward the next one.
    for a, b in zip(timed, timed[1:]):
        a["end"] = round(max(a["end"], min(b["start"], a["end"] + 0.6)), 3)
    for w in timed:
        w["start"], w["end"] = round(max(0, w["start"] - LEAD), 3), round(w["end"] - LEAD, 3)
        w["end"] = max(w["end"], round(w["start"] + 0.12, 3))

    it = iter(timed)
    result = [[next(it) for _ in l] for l in lines]
    Path(out).write_text(json.dumps({"duration": len(data) / SR, "lines": result}, ensure_ascii=False, indent=1))
    weak = [f'{w["text"]}@{w["start"]:.1f}s' for w in timed if w["score"] < 0.3]
    print(f"Timed {len(timed)} words. Low confidence: {', '.join(weak) or 'none'}")


main(*sys.argv[1:5])
