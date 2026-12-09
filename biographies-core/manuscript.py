#!/usr/bin/env python3
"""Check the manuscript and build its index of people.

The written biography lives in manuscript/ as Markdown chapters, in order (01-roots.md,
02-the-farm.md, ...). Each starts with front matter:

    ---
    title: Roots
    years: [1880, 1939]
    stages: [family-roots]
    ---

Plain Markdown, plus a few markers for what Markdown can't say:

    ::photo{id="home-farm-map" caption="The farm in the 1950s."}  a photo (an id from photos/index.yaml)
    ::clip{audio="2026-10-12-01" start="12:04" end="13:10" quote="..."}  an audio clip, with its words
    ```highlight                                                      a short story or quote set apart
    ...
    ```
    [[Uncle Walt]]  or  [[Uncle Walt|Walt]]                           a person, from people.yaml
    <!-- from 2026-10-12-01 @ 12:04 -->                               where a paragraph's facts came from
    <!-- from notes.yaml#first-job -->                               (a session, or a file in the repo)

    python3 biographies-core/manuscript.py check     validate every chapter; list paragraphs with no source
    python3 biographies-core/manuscript.py people    write manuscript/people-index.md

`check` exits with an error if a marker is malformed or points at nothing; paragraphs with no
source note are listed but don't fail it. It also writes dashboard/manuscript-status.md.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import difflib
import pathlib
import re
import sys

import yaml

CORE = pathlib.Path(__file__).resolve().parent
ROOT = CORE.parent
MS = ROOT / "manuscript"
AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".aac", ".mp4", ".caf", ".flac", ".ogg"}

DIRECTIVE = re.compile(r"^::(\w+)\{(.*)\}\s*$")
ATTR = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')
PERSON = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
NOTE = re.compile(r"<!--\s*from\s+(.+?)\s*-->")
SESSION_NOTE = re.compile(r"^(\d{4}-\d{2}-\d{2}-\d+)(?:\s*@\s*(\d{1,2}:\d{2}(?::\d{2})?))?$")
TS = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]")
NEEDS = {"photo": {"id"}, "clip": {"audio", "start", "end", "quote"}}


def to_sec(ts):
    sec = 0
    for p in str(ts).split(":"):
        sec = sec * 60 + int(p)
    return sec


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def load_yaml(path, default):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or default if path.exists() else default
    except Exception as exc:
        sys.exit(f"{path.relative_to(ROOT)} is not valid YAML: {exc}")


class World:
    """Everything a chapter may point at."""

    def __init__(self):
        outline = load_yaml(ROOT / "life-outline.yaml", {})
        self.stages = {s["id"] for s in outline.get("stages") or []}
        self.audio = {p.stem: p for p in (ROOT / "audio").glob("*") if p.suffix.lower() in AUDIO_EXTS}
        self.durations = {}
        for r in (load_yaml(ROOT / "audio" / "SOURCES.yaml", {}) or {}).get("recordings") or []:
            if r.get("file") and r.get("duration_seconds"):
                self.durations[pathlib.Path(str(r["file"])).stem] = float(r["duration_seconds"])
        self.sessions = set(self.audio) | {p.stem for p in (ROOT / "summaries").glob("*.md")}
        index = load_yaml(ROOT / "photos" / "index.yaml", {})
        self.photos = {str(p.get("id")): p for p in (index.get("photos") or [])}
        people = load_yaml(ROOT / "people.yaml", {})
        self.people = []
        self.lookup = {}
        for p in (people.get("people") or []):
            if not p.get("name"):
                continue
            self.people.append(p)
            for n in [p["name"], *(p.get("aliases") or [])]:
                self.lookup[str(n).strip().lower()] = p
        self._transcripts = {}

    def transcript_window(self, session, start, end, pad=60):
        """Words of the clean transcript between start-pad and end+pad seconds."""
        if session not in self._transcripts:
            path = ROOT / "transcripts" / "clean" / f"{session}.md"
            self._transcripts[session] = path.read_text(encoding="utf-8") if path.exists() else None
        text = self._transcripts[session]
        if text is None:
            return None
        marks = [(to_sec(m.group(1)), m.start()) for m in TS.finditer(text)]
        if not marks:
            return words(text)
        a = max([pos for t, pos in marks if t <= start - pad] or [0])
        b = min([pos for t, pos in marks if t > end + pad] or [len(text)])
        return words(text[a:b])


def chapters():
    return sorted(p for p in MS.glob("*.md") if re.match(r"^\d+[-_]", p.name))


def split_front(text):
    if not text.startswith("---"):
        return None, text, 0
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text, 0
    return parts[1], parts[2], parts[0].count("\n") + parts[1].count("\n") + 1


def check_chapter(path, world, errors, unsourced, people_hits):
    rel = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")
    fm_text, body, offset = split_front(text)

    def err(line, msg):
        errors.append(f"{rel}:{line}: {msg}")

    if fm_text is None:
        err(1, "no front matter (title, years, stages)")
        fm = {}
    else:
        try:
            fm = yaml.safe_load(fm_text) or {}
        except Exception as exc:
            err(1, f"front matter is not valid YAML: {exc}")
            fm = {}
    if fm_text is not None:
        if not fm.get("title"):
            err(1, "front matter has no title")
        yrs = fm.get("years")
        if yrs is not None and not (isinstance(yrs, list) and len(yrs) == 2 and all(isinstance(y, int) for y in yrs)):
            err(1, "years should be [from, to]")
        for st in fm.get("stages") or []:
            if world.stages and st not in world.stages:
                err(1, f"stage '{st}' is not in life-outline.yaml")

    lines = body.split("\n")
    in_fence, fence_line, para, para_start = None, 0, [], 0

    def close_para():
        nonlocal para
        if para:
            joined = " ".join(para)
            plain = NOTE.sub("", joined).strip()
            if plain and not NOTE.search(joined) and not plain.startswith("#"):
                unsourced.append(f"{rel}:{para_start}: {plain[:90]}{'…' if len(plain) > 90 else ''}")
        para = []

    for i, line in enumerate(lines):
        n = i + offset + 1
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_fence is None:
                close_para()
                kind = stripped[3:].strip()
                in_fence, fence_line = kind or "code", n
                if kind == "highlight":
                    para_start = n
                continue
            if in_fence == "highlight":
                close_para()
            in_fence = None
            continue
        if in_fence and in_fence != "highlight":
            continue

        for m in PERSON.finditer(line):
            name = m.group(1).strip()
            person = world.lookup.get(name.lower())
            if not person:
                err(n, f"[[{name}]] is not in people.yaml (as a name or alias)")
            else:
                people_hits.setdefault(person["name"], set()).add(path.name)
        for m in NOTE.finditer(line):
            src = m.group(1).strip()
            sm = SESSION_NOTE.match(src)
            if sm:
                if sm.group(1) not in world.sessions:
                    err(n, f"source note names session {sm.group(1)}, which has no audio or summary")
            else:
                target = src.split("#", 1)[0].strip()
                if not target or not (ROOT / target).exists():
                    err(n, f"source note '{src}' is neither a session (2026-10-12-01 @ 12:04) nor a file in the repo")

        dm = DIRECTIVE.match(stripped)
        if stripped.startswith("::") and not dm:
            err(n, "a marker should look like ::photo{id=\"...\"} on its own line")
            continue
        if not dm and re.search(r"::(photo|clip)\{", line):
            err(n, "put ::photo and ::clip markers on a line of their own")
        if dm:
            close_para()
            kind, attrs = dm.group(1), {k: v.replace('\\"', '"') for k, v in ATTR.findall(dm.group(2))}
            if kind not in NEEDS:
                err(n, f"unknown marker ::{kind} (use ::photo or ::clip)")
                continue
            missing = NEEDS[kind] - set(attrs)
            if missing:
                err(n, f"::{kind} is missing {', '.join(sorted(missing))}")
                continue
            if kind == "photo":
                if attrs["id"] not in world.photos:
                    err(n, f"photo '{attrs['id']}' is not in photos/index.yaml (run photos.py index)")
            else:
                check_clip(attrs, world, lambda msg: err(n, msg))
            continue

        if not stripped:
            if in_fence != "highlight":
                close_para()
            continue
        if stripped.startswith("#"):
            close_para()
            continue
        if not para:
            para_start = n
        para.append(stripped)
    close_para()
    if in_fence:
        err(fence_line, f"```{in_fence} block is never closed")
    return fm


def check_clip(a, world, err):
    session = a["audio"]
    if session not in world.audio:
        err(f"clip audio '{session}' is not in audio/")
        return
    try:
        s, e = to_sec(a["start"]), to_sec(a["end"])
    except ValueError:
        err("clip start and end should be mm:ss or h:mm:ss")
        return
    if e <= s:
        err("clip ends before it starts")
        return
    dur = world.durations.get(session)
    if dur and e > dur + 1:
        err(f"clip ends at {a['end']}, after the recording ends")
    if e - s > 300:
        err("clip is longer than 5 minutes; a clip should be one short passage")
    window = world.transcript_window(session, s, e)
    q = words(a["quote"])
    if window is not None and q:
        sm = difflib.SequenceMatcher(None, window, q, autojunk=False)
        found = sum(b.size for b in sm.get_matching_blocks())
        if found < 0.8 * len(q):
            err(f"the clip's quote doesn't match the clean transcript near {a['start']}–{a['end']}")


def cmd_check(_args):
    world = World()
    errors, unsourced, hits = [], [], {}
    chs = chapters()
    for ch in chs:
        check_chapter(ch, world, errors, unsourced, hits)
    out = [f"# Manuscript status ({dt.date.today().isoformat()})", "",
           f"{len(chs)} chapter(s) in manuscript/, {len(world.people)} people in people.yaml.", ""]
    out += ["## Problems to fix"] + ([f"- {e}" for e in errors] or ["- none"])
    out += ["", "## Paragraphs with no source note",
            "Add `<!-- from <session> @ <mm:ss> -->` (or a file such as `corrections.yaml#id`) so every claim can be traced."]
    out += [f"- {u}" for u in unsourced] or ["- none"]
    if chs:
        (ROOT / "dashboard").mkdir(exist_ok=True)
        (ROOT / "dashboard" / "manuscript-status.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    if errors:
        sys.exit(1)


def cmd_people(_args):
    world = World()
    errors, unsourced, hits = [], [], {}
    for ch in chapters():
        check_chapter(ch, world, errors, unsourced, hits)
    titles = {}
    for ch in chapters():
        fm_text, _, _ = split_front(ch.read_text(encoding="utf-8"))
        fm = (yaml.safe_load(fm_text) or {}) if fm_text else {}
        titles[ch.name] = fm.get("title") or ch.stem
    lines = ["# Index of people", "",
             f"_Built {dt.date.today().isoformat()} from people.yaml and the `[[name]]` tags in the chapters. "
             "Derived file: rebuild with `python3 biographies-core/manuscript.py people`._", ""]
    for p in sorted(world.people, key=lambda p: str(p.get("sort") or p["name"]).lower()):
        where = sorted(hits.get(p["name"], ()))
        rel = f", {p['relationship']}" if p.get("relationship") else ""
        aka = f" (also {', '.join(map(str, p['aliases']))})" if p.get("aliases") else ""
        chs = "; ".join(f"[{titles[c]}]({c})" for c in where) or "not in a chapter yet"
        lines.append(f"- **{p['name']}**{aka}{rel}: {chs}")
    MS.mkdir(exist_ok=True)
    (MS / "people-index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote manuscript/people-index.md ({len(world.people)} people)")
    if errors:
        print(f"note: {len(errors)} problem(s) in the chapters; run `manuscript.py check`", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate the chapters and list paragraphs with no source")
    sub.add_parser("people", help="write manuscript/people-index.md")
    args = ap.parse_args()
    {"check": cmd_check, "people": cmd_people}[args.cmd](args)


if __name__ == "__main__":
    main()
