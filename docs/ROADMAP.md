# BiographiesCore roadmap

What the core does today, and the tools planned next. Everything here belongs in the core because
none of it is about a particular person; each biography repo holds only its own recordings,
photos and derived files.

## Today (0.2)

1. **Transcribe** recordings into timestamped raw transcripts (`transcribe.py`).
2. **Clean** transcripts: speakers labeled, timestamps kept, the speaker's words kept (`prompts/clean-transcript.md`).
3. **Summarize** each session: years, life stages, people, places, follow-ups, who told it (`prompts/summarize-session.md`).
4. **Map coverage**: the story map and gaps list, by narrator when there are several (`build_dashboard.py`).
5. **Photos** from Photo Stories exports, and loose photos and maps: pick, verify, import, show on the map (`photos.py`).
6. **Review** derived files against the current toolchain (`review_derived.py`, `toolchain.yaml`).
7. **Several narrators**: below, done in 0.2.
8. **The manuscript**: the format and its checker (`manuscript.py`), an outline and chapter drafts
   (`prompts/build-outline.md`, `prompts/draft-chapter.md`). Done in 0.2.
9. **Story prompts and the interview helper** (`prompts/story-prompts.yaml`, `prep_call.py`). Done in 0.2.
10. **Exports** (0.3): website, print PDFs, audio archive, and the forwarding pages behind the QR codes
    (`export_site.py`, `export_pdf.py`, `export_audio.py`, `export_links.py`).

## Next

### Several narrators (done in 0.2)

A biography of someone who can no longer be interviewed, told through the memories of the people
who knew them: a spouse, siblings, friends. The same tools, with three additions:

- `life-outline.yaml` gains `narrators:` (id, name, relationship), and every session names its
  narrator. The subject may be one of the narrators, or none.
- Summaries tag each segment with who told it. The story map can show coverage by narrator
  ("her childhood comes only from her sister").
- **Different memories are kept, not smoothed.** When two narrators remember an event differently,
  the summary records both under `corrections`, and the biography can tell it both ways.

Consent: whoever records a narrator gets their agreement first. Audio handed to the tools is
treated as consented.

### The manuscript (done in 0.2)

The written biography is itself derived: drafted from transcripts, summaries and photo stories,
then edited by people. It is kept as plain text so every export is made from one place:

- `manuscript/` holds chapters as Markdown, in order.
- A few simple markers carry what plain Markdown can't: a photo with its caption, a highlight box
  (a short story or quote set apart), an audio clip (`recording, start, end`, with a transcript
  line), and people tags (`[[Uncle Walt]]`) that build the index of people.
- Edits by hand are expected. Regeneration after a tool upgrade proposes changes as a pull
  request instead of overwriting human edits.

### Exports (done in 0.3)

All made from the manuscript, photos and audio, by tools in the core:

1. **Website.** A browsable static site: chapters of prose, photos with captions, highlight boxes,
   play buttons for audio clips from the interviews and from photo stories, and navigation by
   chapter, by year (a timeline), and by person (the index). Delivered as a BagIt zip (as Photo
   Stories does) with checksums, so it opens from disk with no server, and can also be hosted.
2. **Print PDF.** Typeset for several page sizes: US Letter and A4 for home printing, and 6×9 in
   and 8.5×11 in (or 8×10 in for a photo-heavy book) for bound printing, with bleed and margins for
   binding. Each audio clip gets a small QR code beside its passage. Photos at print resolution.
   A PDF/A variant for long-term keeping.
3. **Audio archive.** Every recording and clip in a lasting format: FLAC (lossless) for keeping,
   plus small MP3 or AAC copies for listening, with checksums.

### Audio that lasts, and QR codes that keep working

A printed book may outlive any web host. So:

- **QR codes never point at a host directly.** Each one encodes a short permanent address on a
  name the family controls, for example `<domain>/a/<clip-id>`, which forwards to wherever the
  audio lives now. If the host changes, update the forwarding; the printed codes still work.
- **More than one copy.** The same bagged audio archive kept in several places, for example the
  family's cloud storage, a long-term repository such as Zenodo (restricted access is possible),
  and an offline copy on archival media given with the printed book.
- **Private by default.** Clip addresses are unguessable and unlisted. Anything more open is the
  family's choice.

The address is a setting, `link_base` in `publishing.yaml` (defaults in
`biographies-core/publishing.defaults.yaml`). It starts as the A Reflection of You site, which
holds only the small forwarding pages; the audio itself is hosted elsewhere, so no GitHub repo
grows large. Where the audio is hosted first (`audio_hosts`) can stay undefined until it is chosen.

### More exports to consider

- **Audiobook or podcast edition**: the story stitched from the interview clips themselves, in the
  narrators' own voices, with short linking narration.
- **E-book** (EPUB) for e-readers.
- **Short video**: photos with gentle movement over them, set to interview audio.
- **Family tree and people index**: a printable page from the people tags.
- **Keepsakes**: a printed timeline poster, a story-a-day calendar.

## Later

- **Biography builder, next steps**: refine the outline with the interviewer in conversation, and
  suggest which gaps would most improve a thin chapter.
