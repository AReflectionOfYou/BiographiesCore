#!/usr/bin/env python3
"""Transcribe interview audio into timestamped raw transcripts.

Audio in audio/ is the source of truth; this writes derived text to transcripts/raw/.
Runs locally on a Mac. Hour-long files are fine: no need to split recordings.

    pip3 install mlx-whisper          # Apple Silicon (fast)
    # or: pip3 install faster-whisper # any machine
    python3 biographies-core/transcribe.py              # transcribe any audio without a raw transcript
    python3 biographies-core/transcribe.py --force      # redo everything (e.g. after a better model ships)
    python3 biographies-core/transcribe.py --model large-v3

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"
RAW = ROOT / "transcripts" / "raw"
EXTS = {".m4a", ".mp3", ".wav", ".aac", ".mp4", ".caf", ".flac", ".ogg"}


def stamp(seconds: float) -> str:
    s = int(seconds)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# mlx-community names most models whisper-<name>-mlx, but large-v3-turbo has no -mlx suffix.
MLX_REPOS = {"large-v3-turbo": "mlx-community/whisper-large-v3-turbo"}


def run_mlx(path, model):
    import mlx_whisper  # type: ignore
    repo = model if "/" in model else MLX_REPOS.get(model, f"mlx-community/whisper-{model}-mlx")
    out = mlx_whisper.transcribe(str(path), path_or_hf_repo=repo, language="en")
    return [(seg["start"], seg["text"].strip()) for seg in out["segments"]], f"mlx-whisper {repo}"


def run_faster(path, model):
    from faster_whisper import WhisperModel  # type: ignore
    wm = WhisperModel(model, compute_type="int8")
    segs, _ = wm.transcribe(str(path), language="en", vad_filter=True)
    return [(s.start, s.text.strip()) for s in segs], f"faster-whisper {model}"


def transcribe(path, model):
    for engine in (run_mlx, run_faster):
        try:
            return engine(path, model)
        except ImportError:
            continue
    sys.exit("No transcription engine found. Run: pip3 install mlx-whisper  (or faster-whisper)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--force", action="store_true", help="re-transcribe even if a raw transcript exists")
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in AUDIO.iterdir() if p.suffix.lower() in EXTS)
    if not files:
        print(f"No audio found in {AUDIO}")
        return
    for path in files:
        out = RAW / f"{path.stem}.txt"
        if out.exists() and not args.force:
            print(f"skip  {path.name} (already transcribed)")
            continue
        print(f"transcribing {path.name} ...", flush=True)
        segments, engine = transcribe(path, args.model)
        header = ("---\n"
                  f"source: audio/{path.name}\n"
                  "generated_by:\n"
                  f"  step: raw_transcript\n"
                  f"  tool: {engine}\n"
                  f"  date: {dt.date.today().isoformat()}\n"
                  "note: machine output, speakers not labeled; the cleaned copy is in transcripts/clean/\n"
                  "---\n\n")
        body = "\n".join(f"[{stamp(t)}] {text}" for t, text in segments if text)
        out.write_text(header + body + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
