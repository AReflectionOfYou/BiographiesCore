# Prompt: write the session summary that feeds the dashboard
prompt-version: 2

Input: one clean transcript from `transcripts/clean/`, `life-outline.yaml`, the recording's entry
in `audio/SOURCES.yaml` when there is one, and the other summaries in `summaries/` (to spot
contradictions).

Output: `summaries/<session>.md`, following `biographies-core/summary.template.md` exactly (YAML front matter,
then a short prose summary).

The subject and the narrator
- The **subject** is the person the biography is about (`subject` in `life-outline.yaml`). The
  **narrator** is the person telling the story in this session (`narrator` in `audio/SOURCES.yaml`
  or the transcript header, an id from `narrators`). They are the same person when the subject is
  interviewed (relationship `self`), and different when, say, a sister remembers her.
- Years, stages and threads are always about the **subject's** life, worked out from the
  subject's `birth_year`, even when the narrator speaks of their own age ("when I was ten, she
  was already married" is the narrator's age; convert it using what is known of the narrator's
  age, and set `years_confidence: low` if you have to guess).
- Write the summary and topics about the subject, and say who told it when it isn't the subject
  ("Her sister remembers ...").

How to fill it in
- `narrator`: the session's narrator id.
- `summary`: 3–6 sentences, plain language, what this conversation covered.
- `segments`: walk through the conversation in order. Start a new segment whenever the
  conversation moves to a different period of the subject's life or a different subject (it meanders —
  that is expected; a segment may be 30 seconds long). For each:
  - `start`/`end`: timestamps from the transcript.
  - `years`: `[from, to]` — the years the story is ABOUT (not the recording date). Work them out
    from what is said (ages, grades, "the year we married", world events) and the birth year in
    `life-outline.yaml`. If you can only guess, still give your best range and set
    `years_confidence: low`.
  - `stage`: a stage id from `life-outline.yaml`.
  - `threads`: thread ids from that stage that this segment touches.
  - `depth`: `mention` (passing reference), `some` (a few details), or `deep` (a real story with
    detail, feeling, people).
  - `topic`: a few words.
  - `told_by`: only when someone other than the session's narrator tells this part (another
    narrator in the room); their narrator id.
- `people`, `places`: names as the narrator says them, with a few words on who/what.
- `follow_ups`: things the narrator started and didn't finish, names that came up with no story attached,
  and questions the interviewer could ask next time. These are the most useful part — be generous.
- `corrections`: anything that contradicts another session or `life-outline.yaml` (e.g. a
  different year for an event), so the interviewer can check. **When two narrators remember
  something differently, record both and who said each** ("Her brother says the farm was sold in
  1952 (2026-11-02-01); here her sister says 1954."). Never choose between them; the biography
  may tell it both ways.

- `generated_by`: the exact model you are, `summarize-session v<prompt-version above>`, and
  today's date, so later reviews know which summaries came from older tools.

Never add facts that aren't in the transcript.
