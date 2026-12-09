# BiographiesCore

**Public, and never holds personal information.** The shared tools for turning recorded life-story conversations into biographies. Each person's
biography lives in its own private repo, and every one of them runs on this core, so a tool is
improved once and every biography gets it. Part of [A Reflection of You](https://areflectionofyou.github.io/).

## No personal information here, ever

Everything that identifies a person (names, relationships, dates, places, recordings, photos,
transcripts, outlines, settings, even the names of biography repos) lives only in that person's
private biography repo. Anything that isn't personal lives here. The `example/` folder uses a
fictional person and drawn placeholder pictures. Check every change for personal information
before committing it.

## The one rule

**The audio is the source. Everything else is derived.** Transcripts, summaries, the story map,
and eventually the biography itself are all made from the recordings, and should be made again
as transcription and writing tools get better. Every derived file records what made it (its
`generated_by` header), so older output can be told apart from newer.

## What's in the core

| File | What it does |
| --- | --- |
| `transcribe.py` | Transcribes every recording in `audio/` that has no transcript yet into `transcripts/raw/`, with timestamps. Runs locally on a Mac (mlx-whisper) or any machine (faster-whisper); hour-long recordings are fine. |
| `prompts/clean-transcript.md` | How Claude turns a raw transcript into a readable one in `transcripts/clean/`: speakers labeled, timestamps kept, his words kept. |
| `prompts/summarize-session.md` | How Claude writes the per-session summary in `summaries/`: what was covered, tagged by the years and life stages it was about, people, places, follow-ups. |
| `build_dashboard.py` | Builds the story map, `dashboard/index.html`: every year of the person's life shaded by how much it has been talked about, life stages with untouched threads, biggest gaps, follow-ups, and things to double-check. Also writes `dashboard/gaps.md`, a short list to read before the next call. |
| `photos.py` | Brings photos from a Photo Stories export (a BagIt zip) into the biography. `browse` checks the export and makes a picker page to choose only the photos the biography needs; `import` copies those, verifying every file against the export's checksums, and records where they came from; `index` writes `photos/index.yaml`. The dashboard then marks years that have photos, lists years with photos but no conversation, and people in photos who haven't come up. |
| `photos.py add` | Brings in loose images and maps that aren't from Photo Stories (scans, screenshots, a marked-up map) into `photos/loose/<id>/`, each with a `photo.yaml` sidecar (caption, date, place, people; for maps, the `places` shown). `photos.py browse <folder>` makes the same picker page for a folder of images. |
| `manuscript.py` | Checks the written biography in `manuscript/`: photo, clip and people markers, source notes, front matter; lists paragraphs with no source. `manuscript.py people` writes the index of people. |
| `prompts/build-outline.md` | How Claude proposes a chapter outline (`manuscript/outline.yaml`) from the summaries, photos and any legacy draft, for people to edit. |
| `prompts/draft-chapter.md` | How Claude drafts one chapter in the narrators' own words, with a source note on every paragraph, clips and photos. Human edits win: a redraft is proposed as a pull request, never overwritten. |
| `prompts/story-prompts.yaml` | Starter questions with follow-ups, by life stage and thread, worded for the subject and for someone remembering them. |
| `prep_call.py` | Before a call: picks the most useful questions from the untouched threads, people named but with no story yet, facts from the owner's notes not yet told on a recording, ranked follow-ups, photo years and things to double-check. Writes `dashboard/next-call.md`. |
| `export_site.py` | The biography as a static website (chapters, photos, highlight boxes, play buttons for clips and photo stories; navigation by chapter, timeline and people; light and dark; phone and desktop), delivered as a BagIt zip with a `START HERE.html`. Works from disk with no server. |
| `export_pdf.py` | Print-ready PDFs: US Letter and A4 for home printing; 6×9, 8.5×11 and 8×10 in for bound printing, with bleed and binding margins; a QR code beside each clip; a PDF/A copy for keeping. Rendered by headless Chrome. |
| `export_audio.py` | Every recording as the original, FLAC (keeping) and AAC (listening), plus every clip, with checksums, as a BagIt zip. |
| `export_links.py` | The small forwarding pages behind every QR code and audio link (`link_base` + clip id), pointing at the audio host, or saying "not online yet" while no host is set. |
| `review_derived.py` | Compares every derived file's `generated_by` with `toolchain.yaml` and lists what to regenerate, in order, and which chapters a redraft might improve. Writes `dashboard/derived-status.md`. |
| `toolchain.yaml` | The best tools currently used for each step, the budget policy, and how often to review. |
| `life-outline.template.yaml` | A starting outline of life stages and threads worth asking about, and the narrators. |
| `summary.template.md` | The exact shape of a session summary. |

## A biography repo

```
audio/                 source: the recordings, never edited
transcripts/raw/       derived: machine transcript with timestamps
transcripts/clean/     derived: readable transcript
summaries/             derived: one summary per session
photos/                chosen photos from Photo Stories exports and loose photos and maps (source),
                       plus index.yaml (derived)
life-outline.yaml      the shape of this person's life and who tells it (copied from the template, then edited)
people.yaml            the people in the biography, for [[name]] tags and the index of people
manuscript/            the written biography: outline.yaml and chapters, edited by people
dashboard/             derived: story map, gaps, next-call list, derived-content and manuscript status
biographies-core/      a copy of this core, updated by pull request
```

The `example/` folder is a complete small biography of a fictional person, told by him and by his
younger sister, with summaries, two photos from the Photo Stories sample export and a loose map
(drawn placeholder pictures), a one-chapter manuscript using every marker, and a built story map.
Open `example/dashboard/index.html` to see it.

## Finding the gaps

`build_dashboard.py` and `prep_call.py` look for what hasn't been told yet:

- **Years with no real detail**: nothing said, or only passing mentions. A remark that spans many
  years ("the reunions since 1975") counts as a passing mention of each year, not as coverage.
- **Untouched and thin threads** in each life stage of `life-outline.yaml`.
- **People named but with no story yet**, most often named first.
- **Facts from the owner's notes** (`facts:` in `corrections.yaml` or `notes.yaml`, with no
  `confirmed:` session yet): worth asking the narrator to tell in their own words.
- **Follow-ups and things to double-check**, with near-duplicates across sessions merged and the
  rest ranked (raised in more sessions first, then most recent). Each has a short id; list settled
  ones in `resolved.yaml` (by `id`, or by `match`, a few words the item contains) and they stop
  coming back.

## Several narrators

A biography can be told by the subject, by people who knew them, or both. `life-outline.yaml`
lists the `narrators` (id, name, relationship; `self` for the subject), and `audio/SOURCES.yaml`
names each recording's narrator. Summaries record the session's `narrator`, and `told_by` on any
segment someone else tells. The story map can be filtered by narrator and lists the life stages
only one narrator has told. When narrators remember something differently, the summary keeps
both, with who said each; the biography can tell it both ways.

## The manuscript format

Chapters are Markdown files in `manuscript/`, in order (`01-roots.md`, ...), each starting with
front matter (`title`, `years`, `stages`). A few markers carry what Markdown can't:

| Marker | Means |
| --- | --- |
| `::photo{id="..." caption="..."}` | a photo or map from `photos/index.yaml`, on its own line |
| `::clip{audio="2026-10-12-01" start="12:04" end="13:10" quote="..."}` | an audio clip and its exact words |
| ` ```highlight ` ... ` ``` ` | a short story or quote set apart |
| `[[Uncle Walt]]` or `[[Uncle Walt\|Walt]]` | a person from `people.yaml` (by name or alias) |
| `<!-- from 2026-10-12-01 @ 12:04 -->` | where a paragraph's facts come from: a session, or a file such as `corrections.yaml#id` |

`python3 biographies-core/manuscript.py check` validates all of it. The website and print
exports (next) are made from these files.

## Exports

All made from the manuscript, photos and audio into `exports/` (not committed; it is rebuilt any
time). Each clip gets a random, lasting id, kept in `manuscript/clips.yaml` (commit that file:
printed QR codes use the ids). Settings are in `publishing.defaults.yaml`, overridden by a
biography's `publishing.yaml`:

- `link_base`: the permanent address behind every QR code. Only tiny forwarding pages live there.
- `audio_hosts`: where the audio itself is kept. **May be left undefined.** Until it is set, the
  website plays clips from inside itself, QR codes are still printed, and the forwarding pages say
  the recording isn't online yet. Choosing a host later means uploading the clips and running
  `export_links.py` again; printed codes keep working.

The exports need ffmpeg, Google Chrome (or Chromium), Ghostscript for PDF/A, and
`pip3 install segno` for QR codes.

What comes next is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Starting a new biography

1. Create a **private** repo in the A Reflection of You organization, named `<Name>Biography`.
2. Copy `biographies-core/` into it, copy `life-outline.template.yaml` to `life-outline.yaml`,
   and copy `templates/biography-README.md` and `templates/CLAUDE.md` to its `README.md` and `CLAUDE.md`.
3. Copy `templates/update-biographies-core.yml` to `.github/workflows/update-biographies-core.yml`
   so it receives core updates as pull requests. Turn on Settings > Actions > General > Workflow
   permissions > "Allow GitHub Actions to create and approve pull requests". Add the repo to
   `registry.json` here.
4. Get the person's agreement to record and keep the conversations before the first recording.

## Keeping derived content current

Every few months (`review_every_months` in `toolchain.yaml`), check whether better transcription
or writing models are out. If so, update `toolchain.yaml` here (and bump a prompt's
`prompt-version` if the prompt changed) and release a new version. Each biography gets the update
as a pull request; after merging, `python3 biographies-core/review_derived.py` lists what to
regenerate there.

## Releasing

Merge a change that sets `biographies-core/VERSION` and adds a `## x.y.z` section to
`CHANGELOG.md`, then run the **Release** workflow from the Actions tab with that version.

## Licenses

Code is under the MIT License (`LICENSE`). Documentation and other non-code content in this repo
are under CC BY 4.0 (`LICENSE-CONTENT`). Biography repos are separate and private: their
recordings, transcripts and summaries belong to the family and are not covered by these licenses.

Copyright, 2026, Michael A. Heroux.
