# Records

Reference of the `workspace-management` skill: the origin rule (what is a
record), the sidecar and the record's files, the sidecar keys and the
transcription rule. Link rule: `linking.md`.

## The Origin Rule

**Records are the inputs: everything the user or a third party provides is
a record.** A doctor's letter, a lab result, an external coach's plan, a
note the user wrote, a photo, a video, a voice memo, a data export.

**Sessions and dossiers are what the coach produces.** A session discusses
records. A dossier is updated in a session and links the records it uses.
A longitudinal blood panel is a dossier, and each lab report behind it is a
record.

**What the user says or writes in the conversation is not a record.** It
stays in the session that records the conversation. A document from an
outside source that the user pastes into the chat is a record.

## File Shape

```
records/{YYYY}/
├── 260601-blood-panel.md          # sidecar: frontmatter + transcription
├── 260601-blood-panel.pdf         # one file: next to the sidecar
├── 260914-physio-assessment.md    # sidecar
└── 260914-physio-assessment/      # several files: the file folder
    ├── 260914-letter.pdf
    ├── 260914-exercise-plan.pdf
    ├── 260914-hip-flexion-angle.jpg
    ├── 260914-single-leg-squat.jpg
    └── 260914-gait-video.mp4
```

- The sidecar `{YYMMDD}-{slug}.md` is the record: one flat file. Its body
  is the transcription. `[[{YYMMDD}-{slug}]]` links the record.
- `{YYMMDD}` equals `date:`, and `{YYYY}` is the year of that date
  (`validate` keeps them in agreement). The slug says what the record is
  and who it is from (`260401-arztbrief-rueckenklinik`).
- Files of the same origin and day that belong together are one record.
- The record's files carry its name. One file is `{YYMMDD}-{slug}.{ext}`
  next to the sidecar. Several files go into the file folder
  `{YYMMDD}-{slug}/`. A record without a file is the sidecar alone.
- A file in the file folder is named `{YYMMDD}-{slug}.{ext}`, with the
  record's date and a slug of its own. A `.md` in the file folder never
  takes the name of the record or of another doc.
- When a second file arrives, the first one moves into the file folder and
  gets its own `{YYMMDD}-{slug}.{ext}` name, and the sidecar's link
  follows.
- Every `.md` file directly in `records/{YYYY}/` is a sidecar. A Markdown
  file that belongs to a record goes into the file folder, also when it is
  the only file.
- The sidecar links its files with relative links. Other docs link the
  record, not its files.
- A record has no status, no archive and no lifecycle. It is written once.
  Adding a file is the one change it allows after that. Fix a transcription
  error in place.

## Sidecar Keys

Key set in `SKILL.md`; scaffold: `templates/record-template.md`.

- `date` is the day the material is of: issued, measured, examined,
  recorded or written. Material without a date takes the day it was
  received.
- `source` names who the material is from: the clinic and doctor, the lab,
  the external coach, or the user. Add the capture path when the source is
  not a clean document (OCR from a photo, translated, typed from paper,
  exported from an app).

## Transcription

**The transcription keeps what matters for coaching and leaves out
administration**: bank details, addresses, invoice and insurance numbers,
billing text. The original keeps everything.

**Reproduce, do not rewrite.** Keep the source's wording, headings and
structure. Add structure only where the source had none. The coach's
assessment (what it means, what to do differently, where the coach
disagrees) goes in the coaching session. A correction is an inline erratum,
only where the source is factually wrong, in one form:
`[erratum: left knee, not right]`. Litmus test: would the author say "that's
not in my report"? Then it does not belong in the transcription.

**A file that is not text** (a photo, a video, audio, a data export) gets a
description in place of a transcription: what the file shows or holds. When
the coach cannot read the file, it asks the user what it is.
