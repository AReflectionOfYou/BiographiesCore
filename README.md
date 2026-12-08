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
| `review_derived.py` | Compares every derived file's `generated_by` with `toolchain.yaml` and lists what to regenerate, in order. Writes `dashboard/derived-status.md`. |
| `toolchain.yaml` | The best tools currently used for each step, the budget policy, and how often to review. |
| `life-outline.template.yaml` | A starting outline of life stages and threads worth asking about. |
| `summary.template.md` | The exact shape of a session summary. |

## A biography repo

```
audio/                 source: the recordings, never edited
transcripts/raw/       derived: machine transcript with timestamps
transcripts/clean/     derived: readable transcript
summaries/             derived: one summary per session
photos/                chosen photos from Photo Stories exports (source), plus index.yaml (derived)
life-outline.yaml      the shape of this person's life (copied from the template, then edited)
dashboard/             derived: story map, gaps, derived-content status
biographies-core/      a copy of this core, updated by pull request
```

The `example/` folder is a complete small biography of a fictional person, with summaries, two
photos from the Photo Stories sample export (drawn placeholder pictures), and a built story map. Open `example/dashboard/index.html` to see it.

What comes next (several narrators, the manuscript, website and print exports, lasting audio
with QR codes) is in [docs/ROADMAP.md](docs/ROADMAP.md).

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
