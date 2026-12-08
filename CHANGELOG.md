# Changelog

Every release is a version tag (`v0.1.0`) with a section here. Biography repos record the version
they carry in `biographies-core/VERSION`. A breaking change, one that needs a biography repo to
change its own files, is marked **Breaking** with the steps to follow.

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
