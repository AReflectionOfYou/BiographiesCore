#!/usr/bin/env python3
"""Typeset the biography as print-ready PDFs.

    python3 biographies-core/export_pdf.py                 # every page size, plus a PDF/A copy
    python3 biographies-core/export_pdf.py --format 6x9    # one size

Writes exports/pdf/<title>-<size>.pdf, and <title>-letter-pdfa.pdf for long-term keeping.

Sizes: letter and a4 for printing at home; 6x9, 8.5x11 and 8x10 (photo-heavy) for bound printing,
with 1/8 in bleed on every edge and a wider inside margin for the binding.

How: the manuscript becomes one HTML file with print CSS (page sizes, mirrored margins, page
numbers, chapters starting on a right-hand page), rendered by headless Chrome. Chrome was chosen
over a TeX toolchain because the website and the book then share one renderer, it handles photos,
fonts and SVG well, and it is already on most machines and on GitHub's runners. The PDF/A copy is
made by Ghostscript (PDF/A-2b with an sRGB output intent); check it with veraPDF if a library or
archive requires certified PDF/A.

Each audio clip gets a small QR code with its lasting link (link_base + clip id; see
publishing.defaults.yaml). The codes work as soon as the forwarding pages are published, wherever
the audio ends up being hosted.

Needs Google Chrome or Chromium (or set CHROME=/path/to/chrome), Ghostscript for PDF/A, and
`pip3 install segno` for the QR codes.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import glob
import html
import os
import pathlib
import shutil
import subprocess
import sys

CORE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import book as bk  # noqa: E402

ROOT = bk.ROOT
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731

# width, height (inches), bound (bleed + binding margins), body font size (pt)
FORMATS = {
    "letter": (8.5, 11, False, 12),
    "a4": (8.268, 11.693, False, 12),
    "6x9": (6, 9, True, 11),
    "8.5x11": (8.5, 11, True, 12),
    "8x10": (8, 10, True, 12),
}
BLEED = 0.125


def find_chrome():
    cands = [os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    cands += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    sys.exit("Google Chrome or Chromium is needed (or set CHROME=/path/to/chrome).")


def qr_img(url):
    try:
        import segno
    except ImportError:
        sys.exit("pip3 install segno   (makes the QR codes)")
    return segno.make(url, error="m").svg_data_uri(border=0, dark="#000")


def css(fmt):
    w, h, bound, pt = FORMATS[fmt]
    b = BLEED if bound else 0
    top, bottom = 0.8 + b, 0.85 + b
    inside, outside = (0.9 + b, 0.65 + b) if bound else (0.9, 0.9)
    return f"""
@page {{ size: {w + 2 * b}in {h + 2 * b}in; margin: {top}in {outside}in {bottom}in {inside}in;
  @bottom-center {{ content: counter(page); font: 9pt Georgia, serif; color: #555; }} }}
@page :left {{ margin-left: {outside}in; margin-right: {inside}in; }}
@page :right {{ margin-left: {inside}in; margin-right: {outside}in; }}
@page front {{ @bottom-center {{ content: none; }} }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0; font: {pt}pt/1.5 Georgia, "Iowan Old Style", "Times New Roman", serif; color: #111; }}
.front {{ page: front; }}
.title-page {{ height: {h - 2.2}in; display: flex; flex-direction: column; justify-content: center; text-align: center; break-after: page; }}
.title-page h1 {{ font-size: 2.4em; font-weight: normal; margin: 0 0 .3em; }}
.title-page p {{ font-size: 1.1em; color: #444; margin: 0; }}
.toc {{ break-after: page; }} .toc h2 {{ font-weight: normal; }}
.toc ol {{ padding-left: 1.2em; }} .toc li {{ margin: .4em 0; }} .toc .y {{ color: #666; font-size: .85em; }}
.chapter {{ break-before: {"right" if bound else "page"}; }}
.chapter h1 {{ font-weight: normal; font-size: 1.9em; margin: 1.2in 0 .2em; }}
.chapter .years {{ color: #666; margin: 0 0 2em; font-size: .9em; }}
h2, h3 {{ font-weight: normal; break-after: avoid; }}
p {{ margin: 0; text-indent: 1.4em; orphans: 2; widows: 2; text-align: justify; hyphens: auto; }}
h1 + p, h2 + p, h3 + p, .years + p, figure + p, aside + p, ul + p {{ text-indent: 0; }}
figure {{ margin: 1.2em 0; break-inside: avoid; text-align: center; }}
figure img {{ max-width: 100%; max-height: {(h - 2.5) * 0.75:.2f}in; }}
figcaption {{ font-size: .82em; color: #444; margin-top: .4em; font-style: italic; }}
.clip {{ display: flex; gap: .25in; align-items: flex-start; text-align: left; border-top: .5pt solid #999;
  border-bottom: .5pt solid #999; padding: .12in 0; }}
.clip .q {{ flex: 1; }} .clip blockquote {{ margin: 0; font-style: italic; }}
.clip .credit {{ font-size: .8em; color: #555; margin-top: .3em; }}
.clip .code {{ width: .8in; text-align: center; font: 6.5pt/1.2 system-ui, sans-serif; color: #444; word-break: break-all; }}
.clip .code img {{ width: .8in; height: .8in; display: block; margin-bottom: 3pt; }}
aside.highlight {{ border: .75pt solid #888; padding: .1in .18in; margin: 1.2em 0; break-inside: avoid; background: #f3f0ea; }}
aside.highlight p {{ text-indent: 0; }}
.index {{ break-before: {"right" if bound else "page"}; }} .index h1 {{ font-weight: normal; }}
.index p {{ text-indent: 0; margin: .2em 0; font-size: .92em; }}
.colophon {{ break-before: page; font-size: .8em; color: #444; }} .colophon p {{ text-indent: 0; margin: .5em 0; }}
a {{ color: inherit; text-decoration: none; }}
"""


def render(blocks, ctx, title=None):
    out = []
    for b in blocks:
        if b[0] == "h":
            if b[1] == 1 and title and b[2].strip() == title.strip():
                continue
            lvl = min(3, b[1] + 1)
            out.append(f"<h{lvl}>{bk.inline(b[2])}</h{lvl}>")
        elif b[0] == "p":
            out.append(f"<p>{bk.inline(b[1])}</p>")
        elif b[0] == "list":
            out.append("<ul>" + "".join(f"<li>{bk.inline(x)}</li>" for x in b[1]) + "</ul>")
        elif b[0] == "highlight":
            out.append(f'<aside class="highlight">{render(b[1], ctx)}</aside>')
        elif b[0] == "photo":
            attrs, entry = b[1], b[2]
            if not entry or not entry.get("file") or not (ROOT / entry["file"]).exists():
                continue
            src = ROOT / entry["file"]
            name = f"{bk.slug(entry['id'])}{src.suffix.lower()}"
            (ctx["dir"] / "photos").mkdir(exist_ok=True)
            shutil.copyfile(src, ctx["dir"] / "photos" / name)  # full resolution for print
            cap = attrs.get("caption") or entry.get("caption") or ""
            out.append(f'<figure><img src="photos/{e(name)}" alt="{e(cap)}"><figcaption>{e(cap)}</figcaption></figure>')
        elif b[0] == "clip":
            a = b[1]
            cid = ctx["ids"][bk.clip_key(a)]
            link = bk.clip_link(ctx["cfg"], cid)
            code = (f'<div class="code"><img src="{qr_img(link)}" alt="QR code for this recording">'
                    f'{e(link.split("://", 1)[-1])}</div>') if link else ""
            who = ctx["narrator"](a["audio"])
            credit = ", ".join(x for x in [who, f"recorded {a['audio'][:10]}"] if x)
            out.append(f'<figure class="clip"><div class="q"><blockquote>{e(a.get("quote", ""))}</blockquote>'
                       f'<div class="credit">{e(credit)}</div></div>{code}</figure>')
    return "\n".join(out)


def build_html(fmt, book, cfg, ids, narrator, build):
    build.mkdir(parents=True, exist_ok=True)
    ctx = {"dir": build, "ids": ids, "cfg": cfg, "narrator": narrator}
    chs = book["chapters"]

    def yrs(c):
        y = c.get("years")
        return f"{y[0]}–{y[1]}" if y and y[0] != y[1] else (str(y[0]) if y else "")
    body = [f'<section class="front"><div class="title-page"><h1>{e(cfg["book_title"])}</h1>'
            + (f'<p>{e(cfg.get("book_subtitle"))}</p>' if cfg.get("book_subtitle") else "") + "</div>"
            + '<div class="toc"><h2>Contents</h2><ol>'
            + "".join(f'<li>{e(c["title"])} <span class="y">{e(yrs(c))}</span></li>' for c in chs)
            + ("<li>People</li>" if book["people"] else "") + "</ol></div></section>"]
    hits = {}
    for c in chs:
        body.append(f'<section class="chapter"><h1>{e(c["title"])}</h1>'
                    + (f'<p class="years">{e(yrs(c))}</p>' if yrs(c) else "") + render(c["blocks"], ctx, c["title"]) + "</section>")
        for b in bk.walk(c["blocks"]):
            text = b[2] if b[0] == "h" else b[1] if b[0] == "p" else " ".join(b[1]) if b[0] == "list" else ""
            for m in bk.ms.PERSON.finditer(str(text)):
                p = book["world"].lookup.get(m.group(1).strip().lower())
                if p and c["title"] not in hits.setdefault(p["name"], []):
                    hits[p["name"]].append(c["title"])
    if book["people"]:
        rows = "".join(
            f'<p><b>{e(p["name"])}</b>{", " + e(p["relationship"]) if p.get("relationship") else ""}'
            f'{": " + e("; ".join(hits[p["name"]])) if hits.get(p["name"]) else ""}</p>'
            for p in sorted(book["people"], key=lambda p: str(p.get("sort") or p["name"]).lower()))
        body.append(f'<section class="index"><h1>People</h1>{rows}</section>')
    body.append(f'<section class="colophon"><p>{e(cfg["book_title"])}. Made {dt.date.today().isoformat()} with '
                f'BiographiesCore {e(bk.VERSION)}.</p>'
                + ("<p>The QR codes beside the quotations open the recordings of those passages.</p>"
                   if cfg.get("link_base") else "")
                + f"<p>{bk.FOOTER.format(year=dt.date.today().year)}</p></section>")
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(cfg["book_title"])}</title>'
           f'<style>{css(fmt)}</style></head><body>{"".join(body)}</body></html>')
    page = build / "book.html"
    page.write_text(doc, encoding="utf-8")
    return page


def chrome_pdf(chrome, page, out):
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--generate-pdf-document-outline",
           "--allow-file-access-from-files", f"--print-to-pdf={out}", page.as_uri()]
    if os.environ.get("CI"):
        cmd.insert(1, "--no-sandbox")
    subprocess.run(cmd, check=True, capture_output=True)
    if not out.exists() or out.stat().st_size < 1000:
        sys.exit(f"Chrome did not write {out.name}")


def pdfa(src, out, title):
    gs = shutil.which("gs")
    if not gs:
        print("note: Ghostscript (gs) not found; skipped the PDF/A copy. On a Mac: brew install ghostscript", file=sys.stderr)
        return None
    iccs = []
    for pat in ("/usr/local/share/ghostscript/*/iccprofiles/default_rgb.icc",
                "/opt/homebrew/share/ghostscript/*/iccprofiles/default_rgb.icc",
                "/usr/share/ghostscript/*/iccprofiles/default_rgb.icc",
                "/usr/share/color/icc/ghostscript/default_rgb.icc"):
        iccs += glob.glob(pat)
    if not iccs:
        print("note: Ghostscript's sRGB profile not found; skipped the PDF/A copy", file=sys.stderr)
        return None
    icc = sorted(iccs)[-1]
    defs = out.with_suffix(".ps")
    t = title.replace("\\", "").replace("(", "").replace(")", "")
    defs.write_text(f"""%!
/ICCProfile ({icc}) def
[/Title ({t}) /DOCINFO pdfmark
[/_objdef {{icc_PDFA}} /type /stream /OBJ pdfmark
[{{icc_PDFA}} << /N 3 >> /PUT pdfmark
[{{icc_PDFA}} ICCProfile (r) file /PUT pdfmark
[/_objdef {{OutputIntent_PDFA}} /type /dict /OBJ pdfmark
[{{OutputIntent_PDFA}} << /Type /OutputIntent /S /GTS_PDFA1 /DestOutputProfile {{icc_PDFA}} /OutputConditionIdentifier (sRGB) >> /PUT pdfmark
[{{Catalog}} << /OutputIntents [ {{OutputIntent_PDFA}} ] >> /PUT pdfmark
""")
    cmd = [gs, "-dPDFA=2", "-dBATCH", "-dNOPAUSE", "-dNOOUTERSAVE", "-dQUIET", "-sDEVICE=pdfwrite",
           "-sColorConversionStrategy=RGB", "-dPDFACompatibilityPolicy=1", f"--permit-file-read={icc}",
           f"-sOutputFile={out}", str(defs), str(src)]
    subprocess.run(cmd, check=True)
    defs.unlink()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=list(FORMATS), action="append", help="page size (repeatable; default all)")
    ap.add_argument("--no-pdfa", action="store_true", help="skip the PDF/A copy")
    args = ap.parse_args()
    cfg = bk.settings()
    book = bk.load()
    if not book["chapters"]:
        sys.exit("No chapters in manuscript/ yet.")
    ids = bk.assign_clip_ids(book, cfg)
    import export_site  # for the narrator lookup
    narrator = export_site.narrators()
    chrome = find_chrome()
    out_dir = bk.EXPORTS / "pdf"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = bk.slug(cfg["book_title"])
    made = []
    for fmt in args.format or list(FORMATS):
        build = out_dir / "build" / fmt
        if build.exists():
            shutil.rmtree(build)
        page = build_html(fmt, book, cfg, ids, narrator, build)
        out = out_dir / f"{name}-{fmt}.pdf"
        chrome_pdf(chrome, page, out)
        made.append(out)
        if fmt == "letter" and not args.no_pdfa:
            a = pdfa(out, out_dir / f"{name}-letter-pdfa.pdf", cfg["book_title"])
            if a:
                made.append(a)
    shutil.rmtree(out_dir / "build", ignore_errors=True)
    for m in made:
        print(f"wrote {m.relative_to(ROOT)} ({m.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
