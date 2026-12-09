# Changelog

Every release is a version tag (`v0.1.0`) with a section here. Biography repos record the version
they carry in `biographies-core/VERSION`. A breaking change, one that needs a biography repo to
change its own files, is marked **Breaking** with the steps to follow.

## 0.3.1

Better at finding gaps and next topics:

- Years: the story map and gaps list now count a year as covered only when it has some real
  detail. A segment spanning more than 12 years counts as a passing mention of each year, and its
  minutes go to none of them. "Years not yet discussed" becomes "Years with no real detail yet".
- `resolved.yaml`: settled follow-ups and checks, by id or by matching words, drop off the dashboard
  and the before-the-call list. Every follow-up and check now shows a short id.
- Follow-ups and checks are merged across sessions when worded alike, and ranked: raised in more
  sessions first, then most recent. Quick checks now come from all sessions, not just the latest.
- New lists: people named but with no story yet, and facts from the owner's notes
  (`corrections.yaml` or `notes.yaml`) not yet told on a recording. Both feed `prep_call.py`.

Nothing to change in a biography repo. Start a `resolved.yaml` when something is settled (see the
example's).

## 0.3.0

- **Exports**, all made from the manuscript, photos and audio into `exports/` (ignored by git):
  - `export_site.py`: the biography as a static website, as a validated BagIt zip with a
    `START HERE.html`. Chapters, photos, highlight boxes, play buttons for clips and recorded photo
    stories, a timeline, an index of people; light and dark; phone and desktop; works from disk.
  - `export_pdf.py`: print PDFs in US Letter, A4, 6×9, 8.5×11 and 8×10 in (bound sizes with
    1/8 in bleed and mirrored binding margins), page numbers, chapters starting on a right-hand
    page, a QR code beside each clip, and a PDF/A-2b copy (Ghostscript). Rendered by headless Chrome.
  - `export_audio.py`: originals, FLAC and AAC copies of every recording, and every clip, with
    checksums, as a BagIt zip.
  - `export_links.py`: the forwarding pages behind `link_base` + clip id.
- Clip ids are random and lasting, kept in `manuscript/clips.yaml`.
- `audio_hosts` may be left undefined: the exports all work, and forwarding pages say the
  recording isn't online yet. New settings `book_title` and `book_subtitle`.
- The example's audio is now 30 seconds of generated tone, so its clip can be cut. CI installs
  ffmpeg and Ghostscript and runs every export.

Nothing to change in a biography repo. Add `exports/` to its `.gitignore` (as in
`templates/gitignore`), and commit `manuscript/clips.yaml` once the exports make it.

## 0.2.0

- **Several narrators.** `life-outline.yaml` gains `narrators` (id, name, relationship; `self`
  for the subject), and `audio/SOURCES.yaml` names each recording's narrator. Summaries record
  `narrator`, and `told_by` on segments someone else tells. The story map can be filtered by
  narrator, shows who told each life stage, and lists stages only one narrator has told. When
  narrators disagree, the summary keeps both, with who said each.
- Prompts `clean-transcript` v2 and `summarize-session` v2 handle the subject and the narrator.
  v1 output is still current (`also_current` in `toolchain.yaml`): nothing needs regenerating.
- **Loose photos and maps**: `photos.py add <files or folder> [--kind map]` copies images that
  aren't from Photo Stories into `photos/loose/<id>/` with a `photo.yaml` sidecar;
  `photos.py browse <folder>` makes a picker page for them; `photos/index.yaml` and the story map
  now include them. Maps can list the `places` they show.
- **The manuscript format** (`manuscript/`, chapters in Markdown with `::photo`, `::clip`,
  `highlight` blocks, `[[people]]` from `people.yaml`, and source notes) and `manuscript.py`
  (`check`, `people`).
- **Biography builder**, first version: `prompts/build-outline.md` and `prompts/draft-chapter.md`.
  Human edits win: a redraft is proposed as a pull request. `review_derived.py` lists chapters a
  redraft might improve, and never asks to regenerate them in place.
- **Story prompts** (`prompts/story-prompts.yaml`) and the interview helper `prep_call.py`, which
  writes `dashboard/next-call.md`.
- The example is told by two narrators and has a loose map, `people.yaml` and a one-chapter
  manuscript. CI checks the manuscript and runs the helper.

Nothing to change in a biography repo. To use the new parts: add `narrators` to
`life-outline.yaml` (copy the block from `life-outline.template.yaml`), and copy the new lines in
`templates/biography-README.md` and `templates/CLAUDE.md` into the repo's own.

## 0.1.1

- `transcribe.py`: the default model, large-v3-turbo, now loads. Its mlx-community name is
  `mlx-community/whisper-large-v3-turbo` (no `-mlx` suffix), so 0.1.0 failed to download it.
  `toolchain.yaml` names it the same way.
- The README says BiographiesCore is public and never holds personal information.

## 0.1.0

- First release. `transcribe.py` (local Whisper, timestamped raw transcripts), prompts for cleaning
  transcripts and summarizing sessions, `build_dashboard.py` (the story map: year-by-year coverage,
  life stages and untouched threads, biggest gaps, follow-ups, things to double-check, sessions),
  `review_derived.py` (which derived files were made with older tools or prompts), and
  `toolchain.yaml` (the current best tools, budget policy and review schedule).
- Every derived file records what made it in a `generated_by` header.
- `photos.py`: pick and import photos from Photo Stories BagIt exports (checksums verified, source
  recorded in `bag.yaml`), and show them on the story map.
