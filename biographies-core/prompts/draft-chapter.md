# Prompt: draft one chapter of the biography
prompt-version: 1

Input: one chapter entry in `manuscript/outline.yaml`; the clean transcripts and summaries it
draws on; `photos/index.yaml`; `people.yaml`; `life-outline.yaml`; any notes the owner keeps of
facts not in the recordings (for example `corrections.yaml`), and the chapter file if it already
exists.

Output: `manuscript/<file from the outline>`, in the manuscript format (see
`biographies-core/manuscript.py`), then run `python3 biographies-core/manuscript.py check` and fix
every problem it reports.

**Human edits win.** If the chapter file already exists, someone may have edited it. Never
overwrite it. Make the new draft on a new git branch (`redraft/<chapter>`) and open a pull request
(or, without git, write `<file>.proposed.md`), and say in a few lines what changed and why. The
owner decides what to keep.

How to write it
- **The narrators' own words come first.** Quote them where their words are better than any
  paraphrase: turns of phrase, dialect, the way they tell a joke. Quotes are exact, from the clean
  transcript. Don't polish them.
- The prose between quotes is plain, warm and specific: names, places, prices, weather, what
  things looked like. No filler ("little did he know"), no grand summing up, no moral at the end.
- Write about the subject in the third person, past tense, unless the owner has chosen otherwise
  (`voice:` in `manuscript/outline.yaml`).
- **Every paragraph carries a source note**, `<!-- from 2026-10-12-01 @ 12:04 -->`, or, for a fact
  from the owner's notes, the file (`<!-- from notes.yaml#first-job -->`). A paragraph that
  draws on several places carries several notes.
- **Where narrators or sessions disagree, tell it both ways** ("He remembered it as 1952; his
  sister was sure it was the spring of 1953.") unless the owner has settled it.
- Add one or two `::clip{...}` markers per chapter for passages worth hearing in the narrator's own
  voice: 10 to 60 seconds, with the exact words in `quote`.
- Place photos from the outline with `::photo{id="..." caption="..."}` near the text they belong to.
  Write captions from what the photo's sidecar and the transcripts say, nothing more.
- Set apart one short story or quote per chapter, at most, in a ` ```highlight ` block.
- Tag people the first time they appear in a chapter: `[[Uncle Walt]]`. Add anyone new to
  `people.yaml` (name, aliases, relationship) from what the transcripts say.
- Keep out anything a narrator asked to leave out, and anything the owner has marked as held back.
- Mark uncertain names `[?]`, as the transcripts do.

Start the file with:

```
---
title: <from the outline>
years: [<from>, <to>]
stages: [<stage ids>]
generated_by:
  step: chapter
  tool: <exact model name>
  prompt: draft-chapter v1
  date: <YYYY-MM-DD>
---
```

Never add facts that aren't in the transcripts or the owner's notes.
