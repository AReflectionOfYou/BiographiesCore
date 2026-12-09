# <Name>'s Story

Recorded conversations with <Name> about their life, and everything derived from them. The tools
come from [BiographiesCore](https://github.com/AReflectionOfYou/BiographiesCore), kept in
`biographies-core/` and updated by pull request.

**Private repository.** The recordings, transcripts and summaries are family material.

## The one rule

The audio files in `audio/` are the source. Everything else is derived and can be regenerated,
and should be, as transcription and writing tools get better. Every derived file records what
made it, so older output can be told apart from newer.

```
audio/                 source: the recordings, never edited
transcripts/raw/       derived: machine transcript with timestamps
transcripts/clean/     derived: readable transcript, speakers labeled, timestamps kept
summaries/             derived: one short summary per session, tagged by years and life stage
photos/                chosen photos from Photo Stories exports, loose photos and maps (photos/loose/),
                       and index.yaml (derived)
life-outline.yaml      the shape of the person's life: stages, rough years, things worth asking about,
                       and the narrators (who tells the story)
people.yaml            the people in the biography: names, other names, relationship
manuscript/            the written biography: outline.yaml and chapters (01-roots.md, ...), edited by people
dashboard/             derived: the story map (index.html), gaps.md, next-call.md, derived-status.md,
                       manuscript-status.md
biographies-core/      shared tools from BiographiesCore (updated by pull request; don't edit here)
```

Name each recording by date and order, for example `2026-10-12-01.m4a`. The transcript and
summary for it use the same name. List each one in `audio/SOURCES.yaml` with who told the story
(`narrator:`, an id from `narrators` in `life-outline.yaml`).

## Adding a new conversation

1. **Get the recording out of Voice Memos.** On the Mac, open Voice Memos, select the recording,
   and drag it into this repo's `audio/` folder in Finder (or attach it in a chat with Claude, who
   puts it there). Name it `YYYY-MM-DD-NN.m4a`.
2. **Transcribe it.** In Terminal, from the repo folder: `python3 biographies-core/transcribe.py`
   (first time only: `pip3 install mlx-whisper pyyaml`). Full-length recordings are fine.
3. **Clean it and summarize it.** Ask Claude to clean the new raw transcript using
   `biographies-core/prompts/clean-transcript.md` and then summarize it using
   `biographies-core/prompts/summarize-session.md`.
4. **Rebuild the map.** `python3 biographies-core/build_dashboard.py`, then open `dashboard/index.html`.
   Before the next call, `python3 biographies-core/prep_call.py` writes `dashboard/next-call.md`:
   a short list of questions for the biggest gaps, people with no story yet, follow-ups and things
   to double-check. When something is settled, add its id to `resolved.yaml` so it stops coming back.
5. **Commit.** In GitHub Desktop, write a short summary ("Session 2026-10-12-01") and click
   **Commit to main**, then **Push origin**.

## Adding photos from Photo Stories

A Photo Stories export is one zip (a BagIt bag). Keep the zip itself somewhere safe, such as
Dropbox: it is the source, and usually too big for the repo. Bring in only the photos the
biography needs:

1. `python3 biographies-core/photos.py browse <the zip>` checks the export and writes a picker page
   next to it. Open it, filter by decade, person or words, tick the photos, and click
   **Download selection**.
2. `python3 biographies-core/photos.py import <the zip> --select <the downloaded file>` copies just
   those photos into `photos/`, checking each file, with their stories and any recorded audio.
   Run it again later with more photos; it adds to what's there.
3. Rebuild the map. Years with photos but no conversation, and people in photos who haven't come
   up, appear under **From the photos**: good things to ask about next time.

## Adding loose photos and maps

For images that aren't from Photo Stories (a scan, a screenshot, a map someone marked up):
`python3 biographies-core/photos.py add <files or a folder>` (add `--kind map` for maps) copies
each into `photos/loose/` with a `photo.yaml` to fill in: caption, date, place, people, and for a
map the `places` it shows. For a big folder, `photos.py browse <folder>` makes the same picker page.

## Writing the biography

1. Ask Claude to propose an outline with `biographies-core/prompts/build-outline.md`. It writes
   `manuscript/outline.yaml`; edit it until the chapters feel right.
2. Ask Claude to draft one chapter at a time with `biographies-core/prompts/draft-chapter.md`.
   Then edit the chapter by hand as much as you like: your edits always win. A redraft comes as a
   pull request for you to review, never as an overwrite.
3. `python3 biographies-core/manuscript.py check` checks the photo, clip and people markers and
   lists paragraphs with no source note. `manuscript.py people` writes the index of people.

## Exports

Once there are chapters: `python3 biographies-core/export_site.py` (the website, as a zip to keep
or share), `export_pdf.py` (print-ready PDFs), `export_audio.py` (every recording and clip, for
keeping) and `export_links.py` (the forwarding pages behind the QR codes). They write to
`exports/`, which isn't committed. Commit `manuscript/clips.yaml` when they change it: the QR
codes depend on it. Where the audio is hosted (`audio_hosts` in `publishing.yaml`) can stay
undefined until it's chosen.

## Keeping derived content current

The tools and the toolchain (`biographies-core/toolchain.yaml`: which model and prompt version is
current for each step) live in BiographiesCore, so they are improved once for every biography.

1. When BiographiesCore releases a new version, this repo gets a pull request within a week. Its
   description lists the derived files here that the new tools make out of date.
2. Merge it in GitHub Desktop (or on github.com), then ask Claude to regenerate what
   `python3 biographies-core/review_derived.py` lists, in order, a few sessions per sitting.
3. Spot-check a few passages against the audio, and compare with the previous version in GitHub
   Desktop's History tab. Keep the new one only if it's better. Then rebuild the dashboard.

## Licenses

Code in `biographies-core/`: MIT License (from BiographiesCore). Interview recordings, transcripts, summaries and dashboards:
private family material, all rights reserved, not for redistribution.

Copyright, 2026, Michael A. Heroux.
