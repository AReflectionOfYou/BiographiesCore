#!/usr/bin/env python3
"""Export the biography as a static website, delivered as a BagIt zip.

    python3 biographies-core/export_site.py

Builds exports/site/ (open exports/site/index.html to look at it) and
exports/<title>-website-<date>.zip, a BagIt 1.0 bag with sha256 manifests and a "START HERE.html".
The site works opened from disk with no server, and can also be hosted as it is.

Chapters, photos with captions, highlight boxes, and play buttons for the audio clips (cut from
the recordings and kept inside the site) and for any recorded Photo Stories stories. Navigation by
chapter, by year (timeline.html) and by person (people.html).

Needs ffmpeg for the clips. Pillow, if installed, makes web-sized copies of the photos.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import html
import io
import pathlib
import shutil
import sys

import yaml

CORE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import book as bk  # noqa: E402

ROOT = bk.ROOT
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731


def narrators():
    outline = yaml.safe_load((ROOT / "life-outline.yaml").read_text()) or {}
    names = {str(n["id"]): n.get("name") or n["id"] for n in outline.get("narrators") or [] if n.get("id")}
    by_session = {}
    src = ROOT / "audio" / "SOURCES.yaml"
    for r in ((yaml.safe_load(src.read_text()) or {}).get("recordings") or []) if src.exists() else []:
        if r.get("file"):
            by_session[pathlib.Path(str(r["file"])).stem] = names.get(str(r.get("narrator")), r.get("narrator"))
    only = next(iter(names.values())) if len(names) == 1 else None
    return lambda session: by_session.get(session) or only


def copy_photo(entry, out_dir, web=True):
    """Copy (and for the web, shrink) a photo; return its file name in out_dir, or None."""
    if not entry or not entry.get("file"):
        return None
    src = ROOT / entry["file"]
    if not src.exists():
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{bk.slug(entry['id'])}{src.suffix.lower()}"
    if web:
        try:
            from PIL import Image
            im = Image.open(src)
            if max(im.size) > 1600:
                im.thumbnail((1600, 1600))
                name = f"{bk.slug(entry['id'])}.jpg"
                im.convert("RGB").save(out_dir / name, "JPEG", quality=85)
                return name
        except Exception:
            pass
    shutil.copyfile(src, out_dir / name)
    return name


def story_audio(entry, out_dir):
    """Recorded Photo Stories stories for a photo, copied into the site. [(file name, teller text)]"""
    out = []
    if not entry or entry.get("export") in (None, "loose"):
        return out
    base = ROOT / "photos" / entry["export"] / entry["id"]
    for i, st in enumerate(entry.get("stories") or []):
        if st.get("audio") and (base / st["audio"]).exists():
            src = base / st["audio"]
            name = f"{bk.slug(entry['id'])}-story-{i + 1}{src.suffix.lower()}"
            out_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, out_dir / name)
            out.append((name, st.get("text") or ""))
    return out


def render_blocks(blocks, ctx, depth=0):
    out = []
    for b in blocks:
        kind = b[0]
        if kind == "h":
            if b[1] == 1 and depth == 0 and b[2].strip() == ctx["title"].strip():
                continue
            lvl = min(4, b[1] + 1)
            out.append(f"<h{lvl}>{bk.inline(b[2], 'people.html')}</h{lvl}>")
        elif kind == "p":
            out.append(f"<p>{bk.inline(b[1], 'people.html')}</p>")
        elif kind == "list":
            out.append("<ul>" + "".join(f"<li>{bk.inline(x, 'people.html')}</li>" for x in b[1]) + "</ul>")
        elif kind == "highlight":
            out.append(f'<aside class="highlight">{render_blocks(b[1], ctx, depth + 1)}</aside>')
        elif kind == "photo":
            attrs, entry = b[1], b[2]
            name = copy_photo(entry, ctx["out"] / "photos")
            cap = attrs.get("caption") or (entry or {}).get("caption") or ""
            if not name:
                continue
            ctx["photos_used"].append((entry, ctx["chapter"]))
            stories = "".join(
                f'<div class="story"><audio controls preload="none" src="audio/{e(n)}" aria-label="Recorded story: {e(cap)}"></audio>'
                f'{"<p>" + e(t) + "</p>" if t else ""}</div>' for n, t in story_audio(entry, ctx["out"] / "audio"))
            out.append(f'<figure class="photo"><img src="photos/{e(name)}" alt="{e(cap)}" loading="lazy">'
                       f'<figcaption>{e(cap)}</figcaption>{stories}</figure>')
        elif kind == "clip":
            a = b[1]
            cid = ctx["ids"][bk.clip_key(a)]
            name = f"{cid}.m4a"
            if not (ctx["out"] / "audio" / name).exists():
                bk.ffmpeg(bk.audio_file(a["audio"]), ctx["out"] / "audio" / name,
                          bk.ms.to_sec(a["start"]), bk.ms.to_sec(a["end"]))
            who = ctx["narrator"](a["audio"])
            when = a["audio"][:10]
            credit = ", ".join(x for x in [who, f"recorded {when}"] if x)
            out.append(f'<figure class="clip"><blockquote>{e(a.get("quote", ""))}</blockquote>'
                       f'<audio controls preload="none" src="audio/{e(name)}" aria-label="Listen: {e(a.get("quote", "")[:60])}"></audio>'
                       f'<figcaption>{e(credit)}</figcaption></figure>')
    return "\n".join(out)


def page(cfg, title, body, nav=""):
    year = dt.date.today().year
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><meta name="generator" content="BiographiesCore {e(bk.VERSION)}">
<title>{e(title)}</title><link rel="stylesheet" href="style.css"></head><body>
<header class="top"><a class="book" href="index.html">{e(cfg['book_title'])}</a>
<nav><a href="index.html">Chapters</a><a href="timeline.html">Timeline</a><a href="people.html">People</a></nav></header>
<main>{body}{nav}</main>
<footer>{bk.FOOTER.format(year=year)}</footer>
</body></html>
"""


CSS = """:root{--bg:#faf7f2;--fg:#2b2622;--muted:#776c62;--card:#fff;--line:#e5ddd2;--accent:#9c4f1e;--hl:#f6ead9}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#1b1916;--fg:#ece4d9;--muted:#a69a8d;--card:#25211d;--line:#3a332c;--accent:#e3a06a;--hl:#2f2720}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:18px/1.65 Georgia,"Iowan Old Style","Times New Roman",serif}
a{color:var(--accent)}a:focus-visible,audio:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.top{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:baseline;justify-content:space-between;padding:14px 16px;border-bottom:1px solid var(--line);font:15px system-ui,sans-serif}
.top .book{font:600 17px Georgia,serif;color:var(--fg);text-decoration:none}.top nav{display:flex;gap:16px}
main{max-width:40em;margin:0 auto;padding:24px 16px 48px}
h1{font-size:2em;line-height:1.2;margin:.4em 0 .2em}h2{font-size:1.35em;margin:1.6em 0 .4em}h3{font-size:1.15em}
.years{color:var(--muted);font:15px system-ui,sans-serif;margin:0 0 1.5em}
figure{margin:1.8em 0}figure.photo img{display:block;width:100%;height:auto;border-radius:4px;background:var(--line)}
figcaption{color:var(--muted);font:15px/1.45 system-ui,sans-serif;margin-top:.5em}
figure.clip{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
figure.clip blockquote{margin:0 0 10px;font-style:italic}audio{width:100%;max-width:100%}
.story{margin-top:8px}.story p{font:15px system-ui,sans-serif;margin:4px 0 0}
aside.highlight{background:var(--hl);border-left:4px solid var(--accent);padding:4px 18px;margin:1.8em 0;border-radius:0 8px 8px 0}
.toc{list-style:none;padding:0}.toc li{padding:10px 0;border-bottom:1px solid var(--line)}.toc .y{color:var(--muted);font:14px system-ui,sans-serif;margin-left:6px}
.pager{display:flex;justify-content:space-between;gap:12px;margin-top:3em;font:15px system-ui,sans-serif}
.decade h2{border-bottom:1px solid var(--line);padding-bottom:4px}.tl li{margin:6px 0}
.person-row{padding:8px 0;border-bottom:1px solid var(--line)}.person-row .rel{color:var(--muted)}
footer{max-width:40em;margin:0 auto;padding:16px 16px 40px;font:12px/1.5 system-ui,sans-serif;color:var(--muted)}footer a{color:var(--muted)}
@media (max-width:520px){body{font-size:17px}h1{font-size:1.6em}}
"""


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    cfg = bk.settings()
    book = bk.load()
    if not book["chapters"]:
        sys.exit("No chapters in manuscript/ yet.")
    ids = bk.assign_clip_ids(book, cfg)
    out = bk.EXPORTS / "site"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "style.css").write_text(CSS, encoding="utf-8")
    ctx = {"out": out, "ids": ids, "narrator": narrators(), "photos_used": []}
    chs = book["chapters"]

    def yrs(ch):
        y = ch.get("years")
        return f"{y[0]}–{y[1]}" if y and y[0] != y[1] else (str(y[0]) if y else "")

    for i, ch in enumerate(chs):
        ctx.update(title=ch["title"], chapter=ch)
        body = f'<h1>{e(ch["title"])}</h1>' + (f'<p class="years">{e(yrs(ch))}</p>' if yrs(ch) else "")
        body += render_blocks(ch["blocks"], ctx)
        prev = f'<a href="{chs[i - 1]["slug"]}.html">← {e(chs[i - 1]["title"])}</a>' if i else "<span></span>"
        nxt = f'<a href="{chs[i + 1]["slug"]}.html">{e(chs[i + 1]["title"])} →</a>' if i + 1 < len(chs) else "<span></span>"
        (out / f'{ch["slug"]}.html').write_text(page(cfg, ch["title"], body, f'<nav class="pager">{prev}{nxt}</nav>'),
                                                encoding="utf-8")

    toc = "".join(f'<li><a href="{c["slug"]}.html">{e(c["title"])}</a><span class="y">{e(yrs(c))}</span></li>' for c in chs)
    (out / "index.html").write_text(page(cfg, cfg["book_title"], f'<h1>{e(cfg["book_title"])}</h1>'
                                         + (f'<p class="years">{e(cfg.get("book_subtitle"))}</p>' if cfg.get("book_subtitle") else "")
                                         + f'<ol class="toc">{toc}</ol>'), encoding="utf-8")

    # timeline: chapters and photos by decade
    events = []
    for c in chs:
        if c.get("years"):
            events.append((c["years"][0], f'<a href="{c["slug"]}.html">{e(c["title"])}</a> <span class="y">{e(yrs(c))}</span>'))
    for entry, c in ctx["photos_used"]:
        if entry and entry.get("years"):
            events.append((entry["years"][0], f'Photo: {e(entry.get("caption") or "")} '
                           f'<span class="y">in <a href="{c["slug"]}.html">{e(c["title"])}</a></span>'))
    events.sort(key=lambda x: x[0])
    tl, dec = "", None
    for y, item in events:
        d = y - y % 10
        if d != dec:
            tl += ("</ul></section>" if dec is not None else "") + f'<section class="decade"><h2>{d}s</h2><ul class="tl">'
            dec = d
        tl += f"<li><b>{y}</b> · {item}</li>"
    tl += "</ul></section>" if dec is not None else "<p>No dates yet.</p>"
    (out / "timeline.html").write_text(page(cfg, "Timeline", "<h1>Timeline</h1>" + tl), encoding="utf-8")

    # people
    hits = {}
    for c in chs:
        for b in bk.walk(c["blocks"]):
            text = b[1] if b[0] in ("p", "h") else " ".join(b[1]) if b[0] == "list" else ""
            if b[0] == "h":
                text = b[2]
            for m in bk.ms.PERSON.finditer(str(text)):
                p = book["world"].lookup.get(m.group(1).strip().lower())
                if p:
                    hits.setdefault(p["name"], []).append(c)
    rows = ""
    for p in sorted(book["people"], key=lambda p: str(p.get("sort") or p["name"]).lower()):
        where = []
        for c in hits.get(p["name"], []):
            if c not in where:
                where.append(c)
        links = ", ".join(f'<a href="{c["slug"]}.html">{e(c["title"])}</a>' for c in where)
        rel = f' <span class="rel">· {e(p["relationship"])}</span>' if p.get("relationship") else ""
        rows += (f'<div class="person-row" id="{bk.slug(p["name"])}"><b>{e(p["name"])}</b>{rel}'
                 f'{"<br>" + links if links else ""}</div>')
    (out / "people.html").write_text(page(cfg, "People", "<h1>People</h1>" + (rows or "<p>No people yet.</p>")),
                                     encoding="utf-8")

    gb = bk.generated_by("site")
    (out / "generated_by.yaml").write_text(yaml.safe_dump({"generated_by": gb}, sort_keys=False), encoding="utf-8")
    title = cfg["book_title"]
    zip_path = bk.EXPORTS / f"{bk.slug(title)}-website-{dt.date.today().isoformat()}.zip"
    bk.write_bag(out, zip_path, {
        "External-Description": f"{title}: the biography as a website. Open START HERE.html.",
        "Bag-Software-Agent": f"BiographiesCore {bk.VERSION} export_site.py",
    }, bk.start_here_page(title, "data/index.html", "The whole site is in the data folder and works with no internet connection."))
    print(f"built exports/site/ ({len(chs)} chapter(s)) and {zip_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
