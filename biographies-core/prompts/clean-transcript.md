# Prompt: clean up a raw interview transcript
prompt-version: 2

Input: one raw transcript from `transcripts/raw/` (machine transcription, or an older transcript
that already existed), plus, when present, the matching audio in `audio/`, its entry in
`audio/SOURCES.yaml`, and `life-outline.yaml`.

Output: `transcripts/clean/<same-name>.md`

Rules
- The audio is the source of truth. The clean transcript is a derived, readable copy of it.
- Keep the speaker's words. Fix transcription errors, punctuation and paragraphing; drop filler ("um", "uh",
  false starts, repeated words) only where it adds nothing. Never paraphrase, summarize, merge
  stories, or smooth their grammar into someone else's voice. Keep dialect and turns of phrase.
- Label speakers by name. The interviewer is `interviewer` in `life-outline.yaml`. The person
  telling the story is the session's narrator (its `narrator` in `audio/SOURCES.yaml`, an id from
  `narrators` in `life-outline.yaml`); use that narrator's `name`. If only the subject is a
  narrator, that is the subject. When someone else joins in (a spouse in the room, a sibling on
  speaker), label them by name if it is clear who they are, otherwise as "Second speaker".
  Start a new paragraph at each speaker change.
- The narrator is not always the subject. When a narrator talks about the subject, keep their words
  as said ("she", "Mom", "my sister"); never rewrite them as if the subject were speaking.
- Keep a timestamp `[mm:ss]` (or `[h:mm:ss]`) at the start of each speaker turn, taken from the
  raw transcript, so any passage can be found in the audio.
- Names of people and places you are unsure of: keep the best guess and mark it `[?]`.
  Inaudible stretches: `[inaudible]`. Never invent content to fill a gap.
- Start the file with a short header:

```
---
session: <id, e.g. 2026-10-12-01>
recorded: <YYYY-MM-DD>
audio: audio/<file name>
raw: transcripts/raw/<file name>
narrator: <narrator id>
generated_by:
  step: clean_transcript
  tool: <exact model name, e.g. claude-opus-5-5>
  prompt: clean-transcript v<prompt-version above>
  inputs: <raw transcript, plus "audio" if you listened to it>
  date: <YYYY-MM-DD>
---
```
