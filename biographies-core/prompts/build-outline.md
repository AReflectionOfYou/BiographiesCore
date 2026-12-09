# Prompt: propose a chapter outline for the biography
prompt-version: 1

Input: every summary in `summaries/`, `life-outline.yaml`, `photos/index.yaml`, `people.yaml` if
present, any notes the owner keeps of facts not in the recordings (for example `corrections.yaml`),
and, if there is one, the legacy draft in `manuscript/legacy/` (only as a starting point for shape;
never as a source of facts).

Output: `manuscript/outline.yaml`, for the owner to edit. If it already exists, **do not overwrite
it**: write `manuscript/outline.proposed.yaml` and say in a few lines what you would change and why.

What a good outline looks like
- Chapters follow the life, mostly in order, but are built around **stories**, not years. A
  chapter is the length of a long magazine piece: usually 2,000 to 5,000 words of material.
- Each chapter has a title in plain words (not "Chapter 3: The Early Years"), the years and stages
  it covers, and the sessions and timestamps it draws on, so a draft can find its material.
- Use the narrators' strongest stories as anchors. A `deep` segment is a likely centerpiece; a
  string of `mention`s is not enough for a chapter of its own.
- Say where the material is thin, and what to ask on the next call to fill it.
- Where narrators or sessions disagree (`corrections`), note it in the chapter's `open_questions`;
  don't settle it.

Format

```yaml
generated_by:
  step: outline
  tool: <exact model name>
  prompt: build-outline v1
  date: <YYYY-MM-DD>
chapters:
  - file: 01-roots.md
    title: <plain title>
    years: [1880, 1939]
    stages: [family-roots]
    anchors:                    # the stories the chapter is built around
      - "2026-10-12-01 @ 00:00-25:00: the farmhouse and his brothers"
    draws_on: [2026-10-12-01, 2026-10-19-01]
    photos: [<ids from photos/index.yaml>]
    clips:                      # passages worth hearing in their own voice
      - "2026-10-12-01 @ 25:06-25:20: \"he was never the same\""
    thin: <what is missing>
    open_questions: [<contradictions or gaps to settle with the narrator>]
```

Never add facts that aren't in the summaries, transcripts or the owner's notes.
