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
import re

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


def tool_notes(gb, want):
    """How a generated_by header differs from the toolchain's current step (empty if it doesn't).
    A step's `also_current` lists older prompt versions whose output is still as good."""
    notes = []
    if str(gb.get("tool", "")) != str(want["tool"]):
        notes.append(f"made with {gb.get('tool')}, current is {want['tool']}")
    ok = [str(want.get("prompt", ""))] + [str(x) for x in want.get("also_current") or []]
    if want.get("prompt") and str(gb.get("prompt", "")) not in ok:
        notes.append(f"prompt {gb.get('prompt')}, current is {want['prompt']}")
    return notes


SOURCE_NOTE = re.compile(r"<!--\s*from\s+(\d{4}-\d{2}-\d{2}-\d+)")


def review_chapters(steps):
    """Chapters are edited by people, so they are never regenerated in place. List the ones a newer
    tool or prompt, or newer summaries of the sessions they draw on, might improve."""
    out = []
    want = steps.get("chapter")
    for ch in sorted((ROOT / "manuscript").glob("[0-9]*.md")):
        gb = (header(ch) or {}).get("generated_by") or {}
        if not gb or not want:
            continue  # written by hand: nothing to compare
        notes = tool_notes(gb, want)
        drafted = str(gb.get("date", ""))
        cited = sorted(set(SOURCE_NOTE.findall(ch.read_text(encoding="utf-8"))))
        newer = [s for s in cited if made_on(ROOT / "summaries" / f"{s}.md") > drafted]
        if newer:
            notes.append(f"summaries regenerated since it was drafted: {', '.join(newer)}")
        if notes:
            out.append(f"{ch.relative_to(ROOT)}: " + "; ".join(notes))
    return out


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
            notes += tool_notes(gb, want)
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
    chapters = review_chapters(steps)
    if chapters:
        out += ["", "## Chapters that a redraft might improve",
                "People edit chapters, so these are never regenerated in place. If it seems worth it, ask Claude to "
                "follow biographies-core/prompts/draft-chapter.md and propose the changes as a pull request."]
        out += [f"- {x}" for x in chapters]
    out += ["", "After regenerating, spot-check a few passages against the audio and compare with the previous "
            "version in git history (GitHub Desktop → History). Keep the new one only if it's better."]
    (ROOT / "dashboard").mkdir(exist_ok=True)
    (ROOT / "dashboard" / "derived-status.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
