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
photos/                chosen photos from Photo Stories exports, and index.yaml (derived)
life-outline.yaml      the shape of the person's life: stages, rough years, things worth asking about
dashboard/             derived: the story map (index.html), gaps.md, derived-status.md
biographies-core/      shared tools from BiographiesCore (updated by pull request; don't edit here)
```

Name each recording by date and order, for example `2026-10-12-01.m4a`. The transcript and
summary for it use the same name.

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
   Before the next call, `dashboard/gaps.md` is the short list of what to ask about.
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
