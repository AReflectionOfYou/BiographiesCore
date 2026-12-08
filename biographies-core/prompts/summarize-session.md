# Prompt: write the session summary that feeds the dashboard
prompt-version: 1

Input: one clean transcript from `transcripts/clean/`, and `life-outline.yaml`.

Output: `summaries/<session>.md`, following `biographies-core/summary.template.md` exactly (YAML front matter,
then a short prose summary).

How to fill it in
- `summary`: 3–6 sentences, plain language, what this conversation covered.
- `segments`: walk through the conversation in order. Start a new segment whenever the
  conversation moves to a different period of the subject's life or a different subject (it meanders —
  that is expected; a segment may be 30 seconds long). For each:
  - `start`/`end`: timestamps from the transcript.
  - `years`: `[from, to]` — the years the story is ABOUT (not the recording date). Work them out
    from what the subject says (ages, grades, "the year we married", world events) and the birth year in
    `life-outline.yaml`. If you can only guess, still give your best range and set
    `years_confidence: low`.
  - `stage`: a stage id from `life-outline.yaml`.
  - `threads`: thread ids from that stage that this segment touches.
  - `depth`: `mention` (passing reference), `some` (a few details), or `deep` (a real story with
    detail, feeling, people).
  - `topic`: a few words.
- `people`, `places`: names as the subject says them, with a few words on who/what.
- `follow_ups`: things the subject started and didn't finish, names that came up with no story attached,
  and questions the interviewer could ask next time. These are the most useful part — be generous.
- `corrections`: anything that contradicts another session or `life-outline.yaml` (e.g. a
  different year for an event), so the interviewer can check.

- `generated_by`: the exact model you are, `summarize-session v<prompt-version above>`, and
  today's date, so later reviews know which summaries came from older tools.

Never add facts that aren't in the transcript.
