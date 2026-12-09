#!/usr/bin/env python3
"""Export every recording and clip in lasting formats, as a BagIt zip.

    python3 biographies-core/export_audio.py

Writes exports/<title>-audio-<date>.zip, a BagIt 1.0 bag holding:

    originals/<session>.<ext>    the recordings exactly as made (the source)
    keeping/<session>.flac       lossless FLAC copies, an open format that will stay readable
    listening/<session>.m4a      small AAC copies for everyday listening
    clips/<clip id>.flac, .m4a   each clip in the manuscript, cut by its start and end
    recordings.yaml              what each file is: date, narrator, length, checksum, clips
    README.txt

The FLAC copies hold exactly the audio decoded from the originals; they can't add quality the
originals didn't have, but they never lose any more. The clips' .m4a files are the ones to put
on the audio host (see audio_hosts in publishing.defaults.yaml).

Needs ffmpeg.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import hashlib
import pathlib
import shutil
import subprocess
import sys

import yaml

CORE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import book as bk  # noqa: E402

ROOT = bk.ROOT

README = """{title}: the recordings

originals/   the recordings exactly as they were made. These are the source.
keeping/     the same audio as FLAC, a lossless open format, for keeping.
listening/   small copies (AAC, .m4a) that play on any phone or computer.
clips/       the passages quoted in the book, by clip id. Each printed QR code opens
             one of these.
recordings.yaml lists every recording with its date, who told the story, its length,
and its checksum.

This is a BagIt bag: manifest-sha256.txt holds a checksum for every file, so a copy can be
checked years from now. Keep copies in more than one place.

{footer}
"""


def duration(path):
    bk.need("ffprobe")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()), 1)
    except ValueError:
        return None


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    cfg = bk.settings()
    book = bk.load()
    ids = bk.assign_clip_ids(book, cfg) if book["chapters"] else {}
    sources = {}
    src = ROOT / "audio" / "SOURCES.yaml"
    if src.exists():
        for r in (yaml.safe_load(src.read_text()) or {}).get("recordings") or []:
            if r.get("file"):
                sources[pathlib.Path(str(r["file"])).stem] = r
    audio = sorted(p for p in (ROOT / "audio").glob("*") if p.suffix.lower() in bk.ms.AUDIO_EXTS)
    if not audio:
        sys.exit("No recordings in audio/.")
    out = bk.EXPORTS / "audio"
    if out.exists():
        shutil.rmtree(out)
    listing = []
    for a in audio:
        (out / "originals").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a, out / "originals" / a.name)
        bk.ffmpeg(a, out / "keeping" / f"{a.stem}.flac", codec="flac")
        bk.ffmpeg(a, out / "listening" / f"{a.stem}.m4a")
        s = sources.get(a.stem, {})
        listing.append({"session": a.stem, "original": f"originals/{a.name}",
                        "recorded": str(s.get("recorded") or a.stem[:10]), "narrator": s.get("narrator"),
                        "duration_seconds": duration(a),
                        "sha256": hashlib.sha256(a.read_bytes()).hexdigest(), "clips": []})
    by_session = {x["session"]: x for x in listing}
    done = set()
    for _ch, c in bk.all_clips(book):
        cid = ids[bk.clip_key(c)]
        if cid in done:
            continue
        done.add(cid)
        s, t = bk.ms.to_sec(c["start"]), bk.ms.to_sec(c["end"])
        src_file = bk.audio_file(c["audio"])
        bk.ffmpeg(src_file, out / "clips" / f"{cid}.flac", s, t, codec="flac")
        bk.ffmpeg(src_file, out / "clips" / f"{cid}.m4a", s, t)
        if c["audio"] in by_session:
            by_session[c["audio"]]["clips"].append({"id": cid, "start": str(c["start"]), "end": str(c["end"]),
                                                    "quote": c.get("quote", "")})
    title = cfg["book_title"]
    (out / "recordings.yaml").write_text(
        yaml.safe_dump({"generated_by": bk.generated_by("audio"), "recordings": listing},
                       sort_keys=False, allow_unicode=True), encoding="utf-8")
    (out / "README.txt").write_text(README.format(
        title=title, footer=f"Copyright, {dt.date.today().year}, Michael A. Heroux (the tools). The recordings "
        "belong to the family and are not licensed for reuse."), encoding="utf-8")
    zip_path = bk.EXPORTS / f"{bk.slug(title)}-audio-{dt.date.today().isoformat()}.zip"
    bk.write_bag(out, zip_path, {
        "External-Description": f"{title}: the recordings and clips, for keeping. See data/README.txt.",
        "Bag-Software-Agent": f"BiographiesCore {bk.VERSION} export_audio.py",
    })
    print(f"wrote {zip_path.relative_to(ROOT)}: {len(listing)} recording(s), {len(done)} clip(s), "
          f"{zip_path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
