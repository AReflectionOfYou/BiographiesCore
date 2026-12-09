#!/usr/bin/env python3
"""Make the small forwarding pages behind every QR code and audio link.

    python3 biographies-core/export_links.py

Each clip has a lasting address, link_base + clip id (for example
https://areflectionofyou.github.io/a/w9efhth5ns). This writes exports/links/a/<clip id>/index.html
for each one. Copy the `a` folder into the site that serves link_base (for A Reflection of You,
the AReflectionOfYou.github.io repo). The pages are tiny, so that repo stays small.

Each page forwards to the clip on the first audio host in audio_hosts (publishing.yaml): the host's
url_prefix + <clip id>.m4a, so put the clips/<clip id>.m4a files from export_audio.py there. While
audio_hosts is empty (the host is undefined), every page says the recording isn't online yet.
Change hosts by changing audio_hosts and running this again; printed QR codes keep working.

The pages name no one and are marked noindex; a clip id is random, so a page can't be found
without its code or link.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import html
import pathlib
import shutil
import sys

CORE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import book as bk  # noqa: E402

ROOT = bk.ROOT

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>A recording</title>{refresh}
<style>body{{font:18px/1.5 Georgia,serif;max-width:32em;margin:3em auto;padding:0 16px;color:#2b2622;background:#faf7f2}}
@media (prefers-color-scheme:dark){{body{{color:#ece4d9;background:#1b1916}}a{{color:#e3a06a}}}}</style></head>
<body>{body}</body></html>
"""


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    cfg = bk.settings()
    book = bk.load()
    ids = sorted(set(bk.assign_clip_ids(book, cfg).values())) if book["chapters"] else []
    # ids kept in clips.yaml from earlier versions of a clip still get pages, so old codes keep working
    import yaml
    path = ROOT / "manuscript" / "clips.yaml"
    if path.exists():
        ids = sorted(set(ids) | {c["id"] for c in (yaml.safe_load(path.read_text()) or {}).get("clips") or []})
    if not ids:
        sys.exit("No clips yet: add ::clip markers to the manuscript.")
    host = bk.audio_host(cfg)
    out = bk.EXPORTS / "links" / "a"
    if out.exists():
        shutil.rmtree(out)
    for cid in ids:
        if host:
            url = html.escape(f"{host['url_prefix']}{cid}.m4a", quote=True)
            page = PAGE.format(refresh=f'<meta http-equiv="refresh" content="0; url={url}">',
                               body=f'<p>Opening the recording… <a href="{url}">Play it here</a> if it doesn\'t start.</p>')
        else:
            page = PAGE.format(refresh="", body="<p>This recording isn't online yet. Please try again later.</p>")
        (out / cid).mkdir(parents=True, exist_ok=True)
        (out / cid / "index.html").write_text(page, encoding="utf-8")
    where = f"forwarding to {host.get('name') or host['url_prefix']}" if host else \
        "saying the recording isn't online yet (no audio host is set)"
    print(f"wrote {len(ids)} page(s) in exports/links/a/, {where}.\n"
          f"Copy exports/links/a/ to the site that serves {cfg.get('link_base')}")


if __name__ == "__main__":
    main()
