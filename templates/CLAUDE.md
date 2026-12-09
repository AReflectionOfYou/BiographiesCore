# Working in this repo

This is a private repo of recorded conversations with one person about their life. The names
of the subject and the interviewer are in `life-outline.yaml`.

- `audio/` is the only source. Never edit, rename or delete audio without the owner asking.
- Everything else is derived. When you create or regenerate a derived file, follow the prompt in
  `biographies-core/prompts/` exactly and fill in its `generated_by` header with your exact model name, the
  prompt name and version, and today's date.
- Never add facts that aren't in the recordings. Mark uncertain names `[?]`.
- Who tells the story: `narrators` in `life-outline.yaml`; each recording's narrator is in `audio/SOURCES.yaml`.
  The narrator is not always the subject: keep their words as said.
- New session workflow: transcribe (`biographies-core/transcribe.py`) → clean (`biographies-core/prompts/clean-transcript.md`)
  → summarize (`biographies-core/prompts/summarize-session.md`) → `python3 biographies-core/build_dashboard.py`.
- Review workflow: `python3 biographies-core/review_derived.py`, then regenerate what it lists, in order.
- Exports: `biographies-core/export_site.py`, `export_pdf.py`, `export_audio.py`, `export_links.py` write to `exports/`
  (not committed). Commit `manuscript/clips.yaml`; never change a clip id in it.
- Settled follow-ups and checks go in `resolved.yaml` (by the id the dashboard shows, with the answer and date).
- Before a call: `python3 biographies-core/prep_call.py` (add `--narrator <id>` when there are several).
- The manuscript (`manuscript/`) is edited by people. Draft with `biographies-core/prompts/draft-chapter.md`; never
  overwrite an existing chapter: propose changes on a branch as a pull request. Run
  `python3 biographies-core/manuscript.py check` after any change; every paragraph needs a source note.
- `biographies-core/` is a vendored copy of AReflectionOfYou/BiographiesCore. Don't edit it here; change the core and release.
