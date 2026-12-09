#!/usr/bin/env python3
"""Bring photos from a Photo Stories export (a BagIt zip) into a biography repo.

A Photo Stories export can be large, and a biography usually needs only some of it. So:

  1. browse   Check the export and make a picker page next to the zip. Open it in a browser,
              filter by decade, person or words, tick the photos the biography needs, and click
              "Download selection".
                python3 biographies-core/photos.py browse ~/Downloads/rose_2026-11-20.zip
  2. import   Copy only the chosen photos into photos/<export name>/, checking every file
              against the export's checksums. Running it again with a bigger selection adds more.
                python3 biographies-core/photos.py import ~/Downloads/rose_2026-11-20.zip \\
                    --select ~/Downloads/photo-selection.json
              (--all imports everything; --ids id1,id2 picks by photo id.)
  3. index    Rebuild photos/index.yaml (derived: dates as years, people, places, stories).
              build_dashboard.py runs this for you.

Loose images and maps (scans, screenshots, a map with someone's markings; anything not from
Photo Stories) go in photos/loose/<id>/, each with a photo.yaml sidecar to fill in:
                python3 biographies-core/photos.py add ~/Desktop/farm-map.jpg --kind map
                python3 biographies-core/photos.py browse ~/Desktop/scans      (picker for a folder)
                python3 biographies-core/photos.py add ~/Desktop/scans --select ~/Downloads/photo-selection.json

The export zip itself is the source. Keep it somewhere safe (it's too big for most repos);
photos/<export name>/bag.yaml records its checksum and exactly what was taken from it.
Each imported photo keeps its untouched original, the working copy and thumbnail if present,
its sidecar (photo.json), and any recorded story audio.

    pip3 install pyyaml          (Pillow is optional: it makes picker previews when a photo has no thumbnail)

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import base64
import datetime as dt
import hashlib
import html
import io
import json
import pathlib
import re
import sys
import zipfile

import yaml

CORE = pathlib.Path(__file__).resolve().parent
ROOT = CORE.parent
PHOTOS = ROOT / "photos"
TOOL = "biographies-core/photos.py"
SIDE_FILES = ("group.json", "contributors.json", "people.json", "collections.json", "events.json",
              "consent.json", "usage.json", "manifest.json")


# ---------------------------------------------------------------- reading a bag
class Bag:
    """A Photo Stories export: a BagIt 1.0 bag inside a zip, with one top folder."""

    def __init__(self, zpath):
        self.path = pathlib.Path(zpath).expanduser().resolve()
        self.zip = zipfile.ZipFile(self.path)
        names = [n for n in self.zip.namelist() if not n.endswith("/")]
        tops = {n.split("/", 1)[0] for n in names}
        if "bagit.txt" in names:
            self.prefix = ""
        elif len(tops) == 1 and f"{next(iter(tops))}/bagit.txt" in names:
            self.prefix = next(iter(tops)) + "/"
        else:
            sys.exit(f"{self.path.name} is not a BagIt export (no bagit.txt).")
        self.name = (self.prefix.rstrip("/") or self.path.stem)
        self.info = self._kv("bag-info.txt")
        self.manifest = {}
        for line in self.read("manifest-sha256.txt").decode("utf-8").splitlines():
            if line.strip():
                h, p = line.split(None, 1)
                self.manifest[p.strip()] = h.lower()

    def read(self, rel):
        return self.zip.read(self.prefix + rel)

    def has(self, rel):
        try:
            self.zip.getinfo(self.prefix + rel)
            return True
        except KeyError:
            return False

    def _kv(self, rel):
        out = {}
        if not self.has(rel):
            return out
        for line in self.read(rel).decode("utf-8").splitlines():
            if ":" in line and not line.startswith((" ", "\t")):
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
        return out

    def json(self, rel, default=None):
        return json.loads(self.read("data/" + rel)) if self.has("data/" + rel) else default

    def check(self, rel):
        """True if the file matches the bag's manifest."""
        want = self.manifest.get(rel)
        return want is not None and hashlib.sha256(self.read(rel)).hexdigest() == want

    def validate(self):
        """Check every payload file against the manifest and the Payload-Oxum. Returns problems."""
        problems = []
        payload = [n[len(self.prefix):] for n in self.zip.namelist()
                   if n.startswith(self.prefix + "data/") and not n.endswith("/")]
        for rel in payload:
            if rel not in self.manifest:
                problems.append(f"not in the manifest: {rel}")
            elif not self.check(rel):
                problems.append(f"checksum mismatch: {rel}")
        for rel in self.manifest:
            if rel not in payload:
                problems.append(f"missing: {rel}")
        oxum = self.info.get("Payload-Oxum")
        if oxum:
            size, count = (int(x) for x in oxum.split("."))
            real = sum(self.zip.getinfo(self.prefix + r).file_size for r in payload)
            if (real, len(payload)) != (size, count):
                problems.append(f"Payload-Oxum says {oxum}, found {real}.{len(payload)}")
        return problems

    def photo_ids(self):
        ids = set()
        for n in self.zip.namelist():
            m = re.match(re.escape(self.prefix) + r"data/photos/([^/]+)/photo\.json$", n)
            if m:
                ids.add(m.group(1))
        return sorted(ids)

    def photo_files(self, pid):
        base = f"data/photos/{pid}/"
        return [n[len(self.prefix):] for n in self.zip.namelist()
                if n.startswith(self.prefix + base) and not n.endswith("/")]

    def zip_sha256(self):
        h = hashlib.sha256()
        with open(self.path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()


# ---------------------------------------------------------------- reading one photo
def edtf_years(s):
    """EDTF date (as Photo Stories writes it) -> (first_year, last_year), or None."""
    if not s:
        return None
    s = str(s).strip().strip("~?%")
    if ".." in s or "/" in s:
        parts = [edtf_years(p) for p in re.split(r"\.\.|/", s.strip("[]{}")) if p.strip()]
        parts = [p for p in parts if p]
        return (min(p[0] for p in parts), max(p[1] for p in parts)) if parts else None
    m = re.match(r"^(\d{2})([\dX])([\dX])", s.replace("x", "X"))
    if not m:
        return None
    y = m.group(0)
    return (int(y.replace("X", "0")), int(y.replace("X", "9")))


def describe(doc, people_by_id):
    """The facts about one photo that a biography cares about."""
    d = doc.get("details") or {}
    names = []
    for p in doc.get("people_in_photo") or []:
        if p.get("removed_at"):
            continue
        person = people_by_id.get(p.get("person_id")) or {}
        names.append(person.get("display_name") or "unnamed person")
    stories = []
    for c in doc.get("contributions") or []:
        if c.get("deleted_at"):
            continue
        text = (c.get("story_text") or c.get("transcript_edited_text") or c.get("typed_text")
                or c.get("transcript") or "").strip()
        if text or c.get("audio_path"):
            stories.append({"kind": c.get("kind"), "text": text, "audio": c.get("audio_path"),
                            "teller": c.get("contributor_id")})
    yrs = edtf_years(d.get("date_edtf"))
    return {
        "caption": d.get("caption") or (doc.get("photo") or {}).get("original_filename"),
        "date_text": d.get("date_text"), "date_edtf": d.get("date_edtf"),
        "years": list(yrs) if yrs else None, "date_certainty": d.get("date_certainty"),
        "place": d.get("place_text"), "event": d.get("event_text"), "notes": d.get("notes"),
        "people": names, "stories": stories,
    }


# ---------------------------------------------------------------- browse
def preview(bag, pid, doc):
    files = doc.get("files") or {}
    for key in ("thumb", "image", "original"):
        rel = files.get(key)
        if not rel or not bag.has(f"data/photos/{pid}/{rel}"):
            continue
        raw = bag.read(f"data/photos/{pid}/{rel}")
        if key == "thumb" and len(raw) < 200_000:
            return "data:image/jpeg;base64," + base64.b64encode(raw).decode()
        try:
            from PIL import Image  # optional
            im = Image.open(io.BytesIO(raw))
            im.thumbnail((360, 360))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=75)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        except Exception:
            if len(raw) < 250_000:
                return "data:image/jpeg;base64," + base64.b64encode(raw).decode()
    return ""


def small_preview(raw):
    """A data: URL preview of an image file's bytes (Pillow if available, else the file if small)."""
    try:
        from PIL import Image  # optional
        im = Image.open(io.BytesIO(raw))
        im.thumbnail((360, 360))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=75)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        if len(raw) < 250_000 and raw[:3] == b"\xff\xd8\xff":
            return "data:image/jpeg;base64," + base64.b64encode(raw).decode()
        if len(raw) < 250_000 and raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "data:image/png;base64," + base64.b64encode(raw).decode()
    return ""


def write_picker(out, items, title, bag_name, problems=()):
    out.write_text(PICKER.replace("__DATA__", json.dumps(items).replace("</", "<\\/"))
                   .replace("__TITLE__", html.escape(title))
                   .replace("__BAG__", html.escape(bag_name))
                   .replace("__PROBLEMS__", json.dumps(list(problems)))
                   .replace("__NEXT__", html.escape(
                       f"python3 {TOOL} add <the folder> --select <the downloaded file>" if bag_name.startswith("loose:")
                       else f"python3 {TOOL} import <the zip> --select <the downloaded file>"))
                   .replace("__YEAR__", str(dt.date.today().year)), encoding="utf-8")


def cmd_browse(args):
    if pathlib.Path(args.zip).expanduser().is_dir():
        return browse_folder(args)
    bag = Bag(args.zip)
    problems = bag.validate()
    people = {p["id"]: p for p in bag.json("people.json", [])}
    already = set((imported_ids().get(bag.name) or []))
    items = []
    for pid in bag.photo_ids():
        doc = json.loads(bag.read(f"data/photos/{pid}/photo.json"))
        if (doc.get("photo") or {}).get("hidden"):
            continue
        info = describe(doc, people)
        size = sum(bag.zip.getinfo(bag.prefix + f).file_size for f in bag.photo_files(pid))
        items.append({"id": pid, "img": preview(bag, pid, doc), "size": size,
                      "imported": pid in already, **info})
    out = pathlib.Path(args.out).expanduser() if args.out else bag.path.with_name(f"{bag.name} - picker.html")
    write_picker(out, items, bag.info.get("External-Description") or bag.name, bag.name, problems)
    print(f"{len(items)} photos. Open this in a browser and tick the ones the biography needs:\n  {out}")
    if problems:
        print(f"warning: the export has {len(problems)} problem(s); import will refuse damaged files:")
        for p in problems[:10]:
            print("  -", p)


# ---------------------------------------------------------------- import
def imported_ids():
    out = {}
    for meta in PHOTOS.glob("*/bag.yaml"):
        data = yaml.safe_load(meta.read_text()) or {}
        out[meta.parent.name] = data.get("photos") or []
    return out


def cmd_import(args):
    bag = Bag(args.zip)
    all_ids = bag.photo_ids()
    if args.all:
        wanted = all_ids
    elif args.ids:
        wanted = [x.strip() for x in args.ids.split(",") if x.strip()]
    elif args.select:
        sel = json.loads(pathlib.Path(args.select).expanduser().read_text())
        if sel.get("bag") and sel["bag"] != bag.name:
            sys.exit(f"That selection was made for {sel['bag']}, not {bag.name}.")
        wanted = sel.get("photos") or []
    else:
        sys.exit("Say which photos: --select <file from the picker>, --ids a,b,c, or --all.")
    unknown = [w for w in wanted if w not in all_ids]
    if unknown:
        sys.exit(f"Not in this export: {', '.join(unknown)}")

    dest = PHOTOS / bag.name
    dest.mkdir(parents=True, exist_ok=True)
    added, bad = [], []
    for pid in wanted:
        files = bag.photo_files(pid)
        damaged = [f for f in files if not bag.check(f)]
        if damaged:
            bad.append((pid, damaged))
            continue
        for rel in files:
            target = dest / rel[len("data/photos/"):]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(bag.read(rel))
        added.append(pid)
    # the small project-wide files, so names, storytellers and consent travel with the photos
    for f in SIDE_FILES:
        if bag.has("data/" + f) and bag.check("data/" + f):
            (dest / "_project").mkdir(exist_ok=True)
            (dest / "_project" / f).write_bytes(bag.read("data/" + f))

    meta_path = dest / "bag.yaml"
    meta = yaml.safe_load(meta_path.read_text()) if meta_path.exists() else {}
    photos = sorted(set(meta.get("photos") or []) | set(added))
    meta.update({
        "source_zip": bag.path.name,
        "source_zip_sha256": bag.zip_sha256(),
        "bag_info": bag.info,
        "photos_in_export": len(all_ids),
        "photos": photos,
        "imported": [*(meta.get("imported") or []),
                     {"date": dt.date.today().isoformat(), "added": len(added), "tool": TOOL}],
    })
    meta_path.write_text("# Where these photos came from. The export zip is the source; keep it safe.\n"
                         + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True), encoding="utf-8")
    consent = bag.json("consent.json", [])
    print(f"imported {len(added)} photo(s) into {dest.relative_to(ROOT)} ({len(photos)} from this export in all)")
    if not consent:
        print("note: this export records no consent statements; make sure the people who told these "
              "stories agreed to their use in the biography.")
    if bad:
        print(f"refused {len(bad)} damaged photo(s); export again and retry:")
        for pid, files in bad:
            print(f"  - {pid}: {', '.join(files)}")
    build_index()


# ---------------------------------------------------------------- loose photos and maps
LOOSE = PHOTOS / "loose"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".webp", ".heic", ".bmp"}
KINDS = ("photo", "map", "document")
LOOSE_HEADER = ("# A loose image (not from Photo Stories). The image file is the source; never edit it.\n"
                "# Fill in what you know; leave the rest empty. date: a year, \"1950s\", or a range \"1948/1952\".\n"
                "# places: for a map, the places it shows (names as the summaries use them).\n")


def loose_candidates(paths):
    """Image files named directly or found (not recursively hidden) inside folders, sorted."""
    found = []
    for p in paths:
        p = pathlib.Path(p).expanduser()
        if p.is_dir():
            found += [f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix.lower() in IMAGE_EXTS
                      and not any(part.startswith(".") for part in f.relative_to(p).parts)]
        elif p.is_file():
            found.append(p)
        else:
            sys.exit(f"Not found: {p}")
    return found


def sha256_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def exif_date(raw):
    """'YYYY-MM-DD' from the camera's EXIF date, if Pillow can read one."""
    try:
        from PIL import Image
        ex = Image.open(io.BytesIO(raw)).getexif()
        v = ex.get(36867) or ex.get_ifd(0x8769).get(36867) or ex.get(306)  # DateTimeOriginal, DateTime
        if v and re.match(r"^\d{4}:\d{2}:\d{2}", str(v)):
            return str(v)[:10].replace(":", "-")
    except Exception:
        pass
    return None


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"([a-z])([A-Z])", r"\1-\2", name).lower()).strip("-")
    return s or "image"


def loose_shas():
    out = {}
    for side in LOOSE.glob("*/photo.yaml"):
        data = yaml.safe_load(side.read_text()) or {}
        if data.get("sha256"):
            out[data["sha256"]] = side.parent.name
    return out


def cmd_add(args):
    files = loose_candidates(args.paths)
    if args.select:
        sel = json.loads(pathlib.Path(args.select).expanduser().read_text())
        if len(args.paths) != 1 or not pathlib.Path(args.paths[0]).expanduser().is_dir():
            sys.exit("--select goes with the one folder the picker was made for.")
        base = pathlib.Path(args.paths[0]).expanduser()
        if sel.get("bag") and sel["bag"] != f"loose:{base.name}":
            sys.exit(f"That selection was made for {sel['bag']}, not loose:{base.name}.")
        wanted = set(sel.get("photos") or [])
        files = [f for f in files if str(f.relative_to(base)) in wanted]
    if not files:
        sys.exit("No image files to add.")
    have = loose_shas()
    added = []
    for f in files:
        raw = f.read_bytes()
        digest = sha256_bytes(raw)
        if digest in have:
            print(f"already here: {f.name} (photos/loose/{have[digest]})")
            continue
        slug = slugify(f.stem)
        n = 2
        while (LOOSE / slug).exists():
            slug = f"{slugify(f.stem)}-{n}"
            n += 1
        dest = LOOSE / slug
        dest.mkdir(parents=True)
        (dest / f.name).write_bytes(raw)
        taken = exif_date(raw)
        side = {
            "id": slug, "file": f.name, "original_name": f.name, "sha256": digest,
            "kind": args.kind, "made_from": None,
            "date": taken[:4] if taken else None, "date_inferred": bool(taken),
            "date_note": "from the camera's EXIF date" if taken else None,
            "place": None, "places": [], "caption": None, "people": [],
            "added": {"date": dt.date.today().isoformat(), "tool": TOOL},
        }
        (dest / "photo.yaml").write_text(LOOSE_HEADER + yaml.safe_dump(side, sort_keys=False, allow_unicode=True),
                                         encoding="utf-8")
        have[digest] = slug
        added.append(slug)
        print(f"added photos/loose/{slug}/  (fill in photo.yaml: caption, date, place, people)")
    build_index()
    print(f"{len(added)} added")


def browse_folder(args):
    base = pathlib.Path(args.zip).expanduser().resolve()
    have = loose_shas()
    items = []
    for f in loose_candidates([base]):
        raw = f.read_bytes()
        taken = exif_date(raw)
        yrs = [int(taken[:4])] * 2 if taken else None
        items.append({"id": str(f.relative_to(base)), "img": small_preview(raw), "size": len(raw),
                      "imported": sha256_bytes(raw) in have, "caption": f.name, "date_text": taken,
                      "years": yrs, "place": None, "notes": None, "people": [], "stories": []})
    out = pathlib.Path(args.out).expanduser() if args.out else base.parent / f"{base.name} - picker.html"
    write_picker(out, items, f"Loose images in {base.name}", f"loose:{base.name}")
    print(f"{len(items)} images. Open this in a browser and tick the ones the biography needs:\n  {out}\n"
          f"Then: python3 {TOOL} add \"{base}\" --select <the downloaded file>")


def loose_entries():
    entries = []
    for side in sorted(LOOSE.glob("*/photo.yaml")):
        d = yaml.safe_load(side.read_text()) or {}
        date = d.get("date")
        s = "" if date is None else str(date).strip()
        yrs = (int(s[:4]), int(s[:4]) + 9) if re.fullmatch(r"\d{3}0s", s) else edtf_years(s)
        entries.append({
            "id": d.get("id") or side.parent.name, "export": "loose", "kind": d.get("kind") or "photo",
            "file": f"photos/loose/{side.parent.name}/{d['file']}" if d.get("file") else None, "thumb": None,
            "caption": d.get("caption"), "date_text": str(date) if date not in (None, "") else None,
            "date_edtf": None, "years": list(yrs) if yrs else None,
            "date_certainty": "inferred" if d.get("date_inferred") else None,
            "place": d.get("place"), "places": d.get("places") or [], "event": None, "notes": d.get("made_from"),
            "people": d.get("people") or [], "stories": [],
        })
    return entries


# ---------------------------------------------------------------- index
def build_index():
    """photos/index.yaml: one entry per imported photo. Derived; rebuilt any time."""
    entries = []
    for meta in sorted(PHOTOS.glob("*/bag.yaml")):
        bdir = meta.parent
        people = {}
        pj = bdir / "_project" / "people.json"
        if pj.exists():
            people = {p["id"]: p for p in json.loads(pj.read_text())}
        for side in sorted(bdir.glob("*/photo.json")):
            doc = json.loads(side.read_text())
            pid = side.parent.name
            files = doc.get("files") or {}
            show = next((files[k] for k in ("image", "original") if files.get(k)), None)
            info = describe(doc, people)
            entries.append({"id": pid, "export": bdir.name,
                            "file": f"photos/{bdir.name}/{pid}/{show}" if show else None,
                            "thumb": f"photos/{bdir.name}/{pid}/{files['thumb']}" if files.get("thumb") else None,
                            **info})
    entries += loose_entries()
    if not entries and not PHOTOS.exists():
        return []
    PHOTOS.mkdir(exist_ok=True)
    doc = {"generated_by": {"step": "photo_index", "tool": TOOL, "date": dt.date.today().isoformat()},
           "photos": entries}
    (PHOTOS / "index.yaml").write_text("# Derived from photos/*/ by biographies-core/photos.py; don't edit.\n"
                                       + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return entries


def cmd_index(_args):
    n = len(build_index())
    print(f"photos/index.yaml: {n} photo(s)")


# ---------------------------------------------------------------- the picker page
PICKER = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Photo Picker</title>
<style>
:root{--bg:#faf7f2;--fg:#2b2622;--muted:#8a7f75;--card:#fff;--line:#e8e1d7;--accent:#b5612b;--sel:#fbe8d6}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#1d1a17;--fg:#eee6dc;--muted:#a3978a;--card:#27231f;--line:#3a342e;--accent:#e09a5b;--sel:#3d2c1d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--bg);border-bottom:1px solid var(--line);padding:12px 16px}
h1{font:600 20px Georgia,serif;margin:0 0 2px}.muted{color:var(--muted)}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}
input,select,button{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 10px}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
main{padding:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;cursor:pointer;display:flex;flex-direction:column}
.card.on{outline:3px solid var(--accent);background:var(--sel)}.card img{width:100%;aspect-ratio:4/3;object-fit:cover;background:var(--line);display:block}
.noimg{aspect-ratio:4/3;display:grid;place-items:center;background:var(--line);color:var(--muted)}
.body{padding:8px 10px 10px}.cap{font-weight:600}.meta{font-size:12px;color:var(--muted)}
.story{font-size:12px;margin-top:4px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.tag{display:inline-block;font-size:11px;border:1px solid var(--line);border-radius:999px;padding:0 6px;margin:4px 4px 0 0}
.warn{background:#fde2e1;color:#7a1f1a;padding:8px 12px;border-radius:8px;margin-top:8px}
footer{padding:16px;font-size:11px;color:var(--muted)}footer a{color:var(--muted)}
</style></head><body>
<header><h1>Pick photos for the biography</h1><div class="muted">__TITLE__</div>
<div id="warn"></div>
<div class="bar"><input id="q" type="search" placeholder="Search captions, places, stories" size="28">
<select id="decade"><option value="">Any decade</option></select><select id="person"><option value="">Anyone</option></select>
<label><input id="stories" type="checkbox"> Only with stories</label>
<label><input id="hideImp" type="checkbox"> Hide already imported</label>
<button id="all">Select shown</button><button id="none">Clear</button>
<span id="count" class="muted"></span><button class="primary" id="dl">Download selection</button></div></header>
<main id="grid"></main>
<footer>Then run: <code>__NEXT__</code><br>
Copyright, __YEAR__, Michael A. Heroux. Code under the <a href="https://opensource.org/license/mit">MIT License</a>. The photos and stories belong to the family.</footer>
<script>
const P=__DATA__,BAG="__BAG__",PROB=__PROBLEMS__,sel=new Set();
if(PROB.length)document.getElementById('warn').innerHTML='<div class="warn">This export has '+PROB.length+' damaged or missing file(s). Damaged photos will be refused on import.</div>';
const e=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const dec=new Set(),ppl=new Set();P.forEach(p=>{if(p.years)for(let d=Math.floor(p.years[0]/10)*10;d<=p.years[1];d+=10)dec.add(d);p.people.forEach(n=>ppl.add(n))});
[...dec].sort().forEach(d=>decade.insertAdjacentHTML('beforeend',`<option value="${d}">${d}s</option>`));
[...ppl].sort().forEach(n=>person.insertAdjacentHTML('beforeend',`<option>${e(n)}</option>`));
const mb=b=>(b/1048576).toFixed(1)+' MB';
function shown(){const q=document.getElementById('q').value.toLowerCase(),d=+decade.value,pe=person.value;
 return P.filter(p=>(!q||[p.caption,p.place,p.date_text,p.notes,...p.stories.map(s=>s.text)].join(' ').toLowerCase().includes(q))
 &&(!decade.value||(p.years&&p.years[0]<=d+9&&p.years[1]>=d))&&(!pe||p.people.includes(pe))
 &&(!stories.checked||p.stories.length)&&(!hideImp.checked||!p.imported))}
function draw(){const s=shown();grid.innerHTML=s.map(p=>`<div class="card${sel.has(p.id)?' on':''}" data-id="${p.id}">
 ${p.img?`<img src="${p.img}" alt="">`:'<div class="noimg">no preview</div>'}<div class="body"><div class="cap">${e(p.caption)}</div>
 <div class="meta">${e(p.date_text||'no date')}${p.place?' · '+e(p.place):''} · ${mb(p.size)}</div>
 ${p.stories[0]?`<div class="story">${e(p.stories[0].text||'(recorded story)')}</div>`:''}
 <div>${p.people.map(n=>`<span class="tag">${e(n)}</span>`).join('')}${p.imported?'<span class="tag">imported</span>':''}</div></div></div>`).join('');count_()}
function count_(){let b=0;P.forEach(p=>{if(sel.has(p.id))b+=p.size});count.textContent=sel.size+' selected · '+mb(b)}
grid.onclick=ev=>{const c=ev.target.closest('.card');if(!c)return;const id=c.dataset.id;sel.has(id)?sel.delete(id):sel.add(id);c.classList.toggle('on');count_()};
['q','decade','person','stories','hideImp'].forEach(id=>document.getElementById(id).addEventListener('input',draw));
all.onclick=()=>{shown().forEach(p=>sel.add(p.id));draw()};none.onclick=()=>{sel.clear();draw()};
dl.onclick=()=>{const blob=new Blob([JSON.stringify({bag:BAG,photos:[...sel]},null,1)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='photo-selection.json';a.click()};
draw();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("browse", help="make a picker page for an export zip, or for a folder of loose images")
    b.add_argument("zip", help="a Photo Stories export zip, or a folder of images")
    b.add_argument("--out", help="where to write the picker page (default: next to the zip)")
    i = sub.add_parser("import", help="copy chosen photos into photos/")
    i.add_argument("zip")
    g = i.add_mutually_exclusive_group()
    g.add_argument("--select", help="selection file downloaded from the picker")
    g.add_argument("--ids", help="comma-separated photo ids")
    g.add_argument("--all", action="store_true")
    a = sub.add_parser("add", help="copy loose images or maps (not from Photo Stories) into photos/loose/")
    a.add_argument("paths", nargs="+", help="image files or folders")
    a.add_argument("--kind", choices=KINDS, default="photo")
    a.add_argument("--select", help="selection file from the picker made for this folder")
    sub.add_parser("index", help="rebuild photos/index.yaml")
    args = ap.parse_args()
    {"browse": cmd_browse, "import": cmd_import, "add": cmd_add, "index": cmd_index}[args.cmd](args)


if __name__ == "__main__":
    main()
