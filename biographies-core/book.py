"""Shared by the export tools: settings, the manuscript as structured chapters, clip ids,
cutting audio, and writing BagIt zips.

Not run directly. See export_site.py, export_pdf.py, export_audio.py and export_links.py.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import datetime as dt
import hashlib
import html
import pathlib
import re
import secrets
import shutil
import subprocess
import sys
import zipfile

import yaml

CORE = pathlib.Path(__file__).resolve().parent
ROOT = CORE.parent
sys.path.insert(0, str(CORE))
import manuscript as ms  # noqa: E402

EXPORTS = ROOT / "exports"
VERSION = (CORE / "VERSION").read_text().strip() if (CORE / "VERSION").exists() else "unknown"
ID_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: easy to read off a page


# ---------------------------------------------------------------- settings
def settings():
    """publishing.defaults.yaml, overridden by the biography's publishing.yaml."""
    out = yaml.safe_load((CORE / "publishing.defaults.yaml").read_text()) or {}
    own = ROOT / "publishing.yaml"
    if own.exists():
        out.update(yaml.safe_load(own.read_text()) or {})
    outline = yaml.safe_load((ROOT / "life-outline.yaml").read_text()) if (ROOT / "life-outline.yaml").exists() else {}
    out.setdefault("book_title", None)
    out["book_title"] = out["book_title"] or f"{outline.get('subject', 'A Life')}'s Story"
    out["subject"] = outline.get("subject")
    return out


def audio_host(cfg):
    """The first audio host ({name, url_prefix}), or None while it is undefined."""
    hosts = cfg.get("audio_hosts") or []
    first = hosts[0] if hosts else None
    return first if first and first.get("url_prefix") else None


def clip_link(cfg, clip_id):
    base = cfg.get("link_base")
    return f"{base.rstrip('/')}/{clip_id}" if base else None


def generated_by(step):
    return {"step": step, "tool": f"biographies-core/export_{step}.py", "core": VERSION,
            "date": dt.date.today().isoformat()}


# ---------------------------------------------------------------- inline Markdown
def inline(text, people_href=None):
    """Escape and render the inline Markdown the manuscript uses: **bold**, *italic*, [text](url),
    [[Person]] / [[Person|shown]]. Source notes are dropped."""
    text = ms.NOTE.sub("", text)
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', out)

    def person(m):
        name, shown = m.group(1).strip(), (m.group(2) or m.group(1)).strip()
        if people_href:
            return f'<a class="person" href="{people_href}#{slug(name)}">{shown}</a>'
        return f'<span class="person">{shown}</span>'
    return ms.PERSON.sub(person, out).strip()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "x"


# ---------------------------------------------------------------- the book
def load():
    """The manuscript as {title, chapters: [{file, slug, title, years, stages, blocks}], people, photos}.
    Blocks: ("h", level, text) ("p", text, sources) ("photo", attrs, entry) ("clip", attrs)
    ("highlight", [("p", text, sources), ...]) ("list", [items])."""
    world = ms.World()
    chapters = []
    for path in ms.chapters():
        fm_text, body, _ = ms.split_front(path.read_text(encoding="utf-8"))
        fm = (yaml.safe_load(fm_text) or {}) if fm_text else {}
        chapters.append({"file": path.name, "slug": slug(path.stem), "title": fm.get("title") or path.stem,
                         "years": fm.get("years"), "stages": fm.get("stages") or [],
                         "blocks": parse_blocks(body, world)})
    return {"chapters": chapters, "people": world.people, "photos": world.photos, "world": world}


def parse_blocks(body, world):
    blocks, para, fence, hl = [], [], None, None
    target = blocks

    def flush():
        nonlocal para
        if para:
            joined = " ".join(para)
            items = [ln for ln in para if re.match(r"^[-*] ", ln)]
            if items and len(items) == len(para):
                target.append(("list", [ln[2:] for ln in para]))
            else:
                target.append(("p", joined, ms.NOTE.findall(joined)))
        para = []

    for line in body.split("\n"):
        s = line.strip()
        if s.startswith("```"):
            if fence is None:
                flush()
                fence = s[3:].strip() or "code"
                if fence == "highlight":
                    hl = []
                    target = hl
                continue
            flush()
            if fence == "highlight":
                blocks.append(("highlight", hl))
                target = blocks
            fence = None
            continue
        if fence and fence != "highlight":
            continue
        dm = ms.DIRECTIVE.match(s)
        if dm:
            flush()
            attrs = {k: v.replace('\\"', '"') for k, v in ms.ATTR.findall(dm.group(2))}
            if dm.group(1) == "photo":
                target.append(("photo", attrs, world.photos.get(attrs.get("id"))))
            elif dm.group(1) == "clip":
                target.append(("clip", attrs))
            continue
        if not s:
            flush()
            continue
        h = re.match(r"^(#{1,4})\s+(.*)$", s)
        if h:
            flush()
            target.append(("h", len(h.group(1)), h.group(2)))
            continue
        if s.startswith("<!--") and s.endswith("-->") and para:
            para.append(s)  # a source note on its own line belongs to the paragraph above
            continue
        if s.startswith("<!--") and s.endswith("-->"):
            if target and target[-1][0] == "p":
                p = target[-1]
                target[-1] = ("p", p[1] + " " + s, p[2] + ms.NOTE.findall(s))
            continue
        para.append(s)
    flush()
    return blocks


def all_clips(book):
    for ch in book["chapters"]:
        for b in walk(ch["blocks"]):
            if b[0] == "clip":
                yield ch, b[1]


def walk(blocks):
    for b in blocks:
        yield b
        if b[0] == "highlight":
            yield from walk(b[1])


# ---------------------------------------------------------------- clip ids
CLIPS_HEADER = ("# Clip ids for the audio clips in the manuscript. Made by the export tools; commit this file.\n"
                "# Never change an id: printed QR codes and links use them. A clip whose start or end\n"
                "# changes gets a new id; old ids stay here so their links keep working.\n")


def clip_key(a):
    return f"{a['audio']} {ms.to_sec(a['start'])}-{ms.to_sec(a['end'])}"


def assign_clip_ids(book, cfg):
    """Give every clip a lasting random id, kept in manuscript/clips.yaml. Returns {key: id}."""
    path = ROOT / "manuscript" / "clips.yaml"
    data = (yaml.safe_load(path.read_text()) or {}) if path.exists() else {}
    clips = data.get("clips") or []
    by_key = {c["key"]: c["id"] for c in clips}
    used = set(by_key.values())
    n = int(cfg.get("clip_id_length") or 10)
    changed = False
    for _ch, a in all_clips(book):
        k = clip_key(a)
        if k in by_key:
            continue
        cid = "".join(secrets.choice(ID_ALPHABET) for _ in range(n))
        while cid in used:
            cid = "".join(secrets.choice(ID_ALPHABET) for _ in range(n))
        used.add(cid)
        by_key[k] = cid
        clips.append({"id": cid, "key": k, "audio": a["audio"], "at": f"{a['start']}-{a['end']}",
                      "quote": a.get("quote", "")[:80], "added": dt.date.today().isoformat()})
        changed = True
    if changed:
        path.parent.mkdir(exist_ok=True)
        path.write_text(CLIPS_HEADER + yaml.safe_dump({"clips": clips}, sort_keys=False, allow_unicode=True),
                        encoding="utf-8")
        print(f"note: new clip ids written to manuscript/clips.yaml; commit it", file=sys.stderr)
    return by_key


# ---------------------------------------------------------------- audio
def need(tool):
    if not shutil.which(tool):
        sys.exit(f"{tool} is needed for this export. On a Mac: brew install {tool}")


def audio_file(session):
    for p in (ROOT / "audio").glob(f"{session}.*"):
        if p.suffix.lower() in ms.AUDIO_EXTS:
            return p
    sys.exit(f"audio/{session}.* not found")


def ffmpeg(src, out, start=None, end=None, codec="aac"):
    """Cut (optionally) and encode. codec: aac (listening copy) or flac (keeping copy)."""
    need("ffmpeg")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", str(start), "-to", str(end)]
    cmd += ["-i", str(src), "-map_metadata", "-1", "-vn"]
    cmd += ["-c:a", "flac"] if codec == "flac" else ["-c:a", "aac", "-b:a", "128k"]
    cmd.append(str(out))
    subprocess.run(cmd, check=True)


# ---------------------------------------------------------------- BagIt
def write_bag(payload_dir, zip_path, info, start_here=None):
    """Zip a BagIt 1.0 bag whose payload is everything in payload_dir; validate it after writing."""
    files = sorted(p for p in payload_dir.rglob("*") if p.is_file())
    top = zip_path.stem
    manifest, total = [], 0
    for p in files:
        raw = p.read_bytes()
        total += len(raw)
        manifest.append(f"{hashlib.sha256(raw).hexdigest()}  data/{p.relative_to(payload_dir).as_posix()}")
    info = {**info, "Bagging-Date": dt.date.today().isoformat(), "Payload-Oxum": f"{total}.{len(files)}"}
    tags = {
        "bagit.txt": "BagIt-Version: 1.0\nTag-File-Character-Encoding: UTF-8\n",
        "bag-info.txt": "".join(f"{k}: {v}\n" for k, v in info.items()),
        "manifest-sha256.txt": "\n".join(manifest) + "\n",
    }
    if start_here:
        tags["START HERE.html"] = start_here
    tagman = "".join(f"{hashlib.sha256(v.encode()).hexdigest()}  {k}\n" for k, v in tags.items())
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in tags.items():
            z.writestr(f"{top}/{k}", v)
        z.writestr(f"{top}/tagmanifest-sha256.txt", tagman)
        for p in files:
            z.write(p, f"{top}/data/{p.relative_to(payload_dir).as_posix()}")
    import photos  # the same BagIt reader the photo import uses
    problems = photos.Bag(zip_path).validate()
    if problems:
        sys.exit(f"{zip_path.name} failed validation: {problems[:5]}")
    return zip_path


def start_here_page(title, target, note):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>
<meta http-equiv="refresh" content="0; url={html.escape(target)}">
<style>body{{font:17px/1.5 Georgia,serif;max-width:36em;margin:3em auto;padding:0 16px}}</style></head>
<body><h1>{html.escape(title)}</h1><p><a href="{html.escape(target)}">Open it here</a>.</p><p>{html.escape(note)}</p></body></html>"""


FOOTER = ("Copyright, {year}, Michael A. Heroux. The code that builds these pages is under the "
          '<a href="https://opensource.org/license/mit">MIT License</a>. The biography\'s words, photos and '
          "recordings belong to the family and are not licensed for reuse.")
