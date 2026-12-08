#!/usr/bin/env python3
"""Review derived content against the current toolchain.

Audio in audio/ is the only source. Everything else is derived and should be regenerated when
better tools arrive. This script reads each derived file's `generated_by` header, compares it
with toolchain.yaml, and reports what is missing, out of date, or untracked.

    python3 biographies-core/review_derived.py

Writes dashboard/derived-status.md and prints the same summary.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import datetime as dt
import pathlib

import yaml

CORE = pathlib.Path(__file__).resolve().parent
ROOT = CORE.parent  # the biography repo that carries this core
AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".aac", ".mp4", ".caf", ".flac", ".ogg"}


def header(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        return None
    try:
        return yaml.safe_load(text.split("---", 2)[1]) or {}
    except Exception:
        return None


def made_on(path):
    """Date a derived file was generated, from its own header (file times aren't kept by git)."""
    gb = ((header(path) or {}).get("generated_by") or {}) if path.exists() else {}
    return str(gb.get("date", ""))


def main():
    # The core's toolchain applies unless the biography repo has its own toolchain.yaml.
    own = ROOT / "toolchain.yaml"
    chain_path = own if own.exists() else CORE / "toolchain.yaml"
    chain = yaml.safe_load(chain_path.read_text())
    steps = chain["steps"]
    audio = sorted(p for p in (ROOT / "audio").glob("*") if p.suffix.lower() in AUDIO_EXTS)
    rows, actions = [], []

    def check(path, step, upstream=None):
        want = steps[step]
        if not path.exists():
            actions.append(f"create {path.relative_to(ROOT)} ({step})")
            return "missing"
        gb = (header(path) or {}).get("generated_by") or {}
        notes = []
        if not gb:
            notes.append("no record of what made it")
        else:
            if str(gb.get("tool", "")) != str(want["tool"]):
                notes.append(f"made with {gb.get('tool')}, current is {want['tool']}")
            if want.get("prompt") and str(gb.get("prompt", "")) != str(want["prompt"]):
                notes.append(f"prompt {gb.get('prompt')}, current is {want['prompt']}")
        if upstream is not None and made_on(upstream) > made_on(path):
            notes.append(f"{upstream.relative_to(ROOT)} was regenerated after it")
        if notes:
            actions.append(f"regenerate {path.relative_to(ROOT)}: " + "; ".join(notes))
            return "stale: " + "; ".join(notes)
        return "current"

    for a in audio:
        raw = ROOT / "transcripts" / "raw" / f"{a.stem}.txt"
        clean = ROOT / "transcripts" / "clean" / f"{a.stem}.md"
        summ = ROOT / "summaries" / f"{a.stem}.md"
        rows.append((a.name, check(raw, "raw_transcript"), check(clean, "clean_transcript", raw),
                     check(summ, "summary", clean)))

    # derived files whose audio isn't in the repo yet (e.g. transcripts that existed before the audio was added)
    stems = {a.stem for a in audio}
    orphans = [p for d in ("transcripts/raw", "transcripts/clean", "summaries")
               for p in (ROOT / d).glob("*") if p.is_file() and not p.name.startswith(("_", "."))
               and p.stem not in stems]

    last = dt.date.fromisoformat(str(chain.get("last_reviewed")))
    due = (dt.date.today() - last).days > 30 * int(chain.get("review_every_months", 3))

    out = [f"# Derived content status ({dt.date.today().isoformat()})", "",
           f"Toolchain last reviewed {last}." + ("  **A toolchain review is due** — check whether better transcription or writing models are available, update toolchain.yaml, and rerun this." if due else ""),
           "", "| audio | raw transcript | clean transcript | summary |", "|---|---|---|---|"]
    out += [f"| {a} | {r} | {c} | {s} |" for a, r, c, s in rows] or ["| (no audio yet) | | | |"]
    if orphans:
        out += ["", "## Derived files with no matching audio in audio/",
                "Add the audio (same file name) so these can be regenerated from the source."]
        out += [f"- {p.relative_to(ROOT)}" for p in sorted(orphans)]
    out += ["", "## To do, in order"] + ([f"- {x}" for x in actions] or ["- nothing; everything is current"])
    out += ["", "After regenerating, spot-check a few passages against the audio and compare with the previous "
            "version in git history (GitHub Desktop → History). Keep the new one only if it's better."]
    (ROOT / "dashboard").mkdir(exist_ok=True)
    (ROOT / "dashboard" / "derived-status.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
