---
name: parallax
description: Bulk-translate scanned PDFs and photos written in Indian languages (Hindi, Gujarati, Marathi, Tamil, Telugu, Bengali, Kannada, Malayalam, Punjabi, Odia, Urdu, Sanskrit and the other Indic languages) into Word and PDF files that show, for every sentence, the original script, an IAST transliteration and an English translation. Uses Sarvam AI to extract the text; Claude writes the transliteration and translation. Use when the user wants Indic-language documents, letters, certificates, books, records or images transliterated or translated into English, especially many at once.
---

# parallax

Turns Indic-language PDFs and images into three-layer documents:

```
original script      आशा है कि आप स्वस्थ होंगे।
IAST (italic)        āśā hai ki āp svastha hoṃge.
English              I hope you are well.
```

Output per input file: `<name>.parallax.docx` and `<name>.parallax.pdf`.
English is the only translation target. Transliteration is always IAST (see `references/iast.md`).

## Scripts

All scripts live in this skill's `scripts/` folder (`SKILL_DIR` below means the folder this file is in).
Run them with `uv run` (installs dependencies automatically from the script header). If `uv` is missing,
use `python3 -m pip install -r SKILL_DIR/requirements.txt` once, then `python3` instead of `uv run`.

| Script | Purpose |
|---|---|
| `extract.py` | Sends files to Sarvam AI Document Intelligence; writes page-wise text blocks |
| `segment.py` | Splits pages into sentence segments for you to fill, then writes the page files |
| `check.py` | Shows which pages still need translating and validates finished pages |
| `build.py` | Renders DOCX and PDF from the translated pages |

Work happens in a work folder (default `./parallax-work`), outputs go to `./parallax-output`. Put both in the
user's current folder unless they say otherwise.

## Workflow

### 1. Set up

- Confirm the inputs: files and/or folders. Supported: PDF, PNG, JPG/JPEG, TIFF, WebP, BMP, GIF, HEIC.
- Ask (or infer from the user's message) the language if it is known. Otherwise Sarvam auto-detects.
- Ask if the documents are handwritten; if so pass `--content-type handwritten` (or `mixed`).
- `SARVAM_API_KEY` must be in the environment or in a `.env` file in the current folder. If `extract.py`
  exits with code 2, tell the user to get a key at https://dashboard.sarvam.ai and how to set it.
  Never print the key or write it into any file other than `.env` if the user asks you to.

### 2. Extract

```bash
uv run SKILL_DIR/scripts/extract.py INPUTS... --work parallax-work [--lang gu-IN] [--content-type handwritten]
```

- Language codes: hi-IN, bn-IN, ta-IN, te-IN, mr-IN, gu-IN, kn-IN, ml-IN, od-IN, pa-IN, as-IN, ur-IN, sa-IN,
  ne-IN, kok-IN, mai-IN, mni-IN, sat-IN, sd-IN, ks-IN, doi-IN, brx-IN (names like `gujarati` also work).
  One `--lang` applies to the whole run; if files are in different known languages, run once per language.
- PDFs over 20 pages are split into 20-page jobs automatically. Files already extracted are skipped, so
  re-running after an error only redoes what failed. `--force` re-extracts.
- The JSON summary lists each document, page count, failed pages and errors. Report failures to the user.

Each page becomes `parallax-work/<doc_id>/source/page_NNN.json`:

```json
{"page": 1, "blocks": [
  {"id": "p1-b1", "type": "section-title", "text": "प्रिय मित्र"},
  {"id": "p1-b2", "type": "paragraph", "text": "आशा है ...", "confidence": 0.71},
  {"id": "p1-b3", "type": "table", "text": "<table>...</table>", "rows": [["नाम", "उम्र"], ["रमेश", "४२"]]}
]}
```

### 3. Transliterate and translate (Claude)

Read `references/iast.md` before starting; follow it exactly.

Get the list of pages to do:

```bash
uv run SKILL_DIR/scripts/check.py --work parallax-work --todo
```

**Recommended: segment.py.** It splits each block into sentences (lines for verse and lists, cells for
tables) and gives each a segment id, so you only write transliterations and translations:

```bash
uv run SKILL_DIR/scripts/segment.py show --work parallax-work --doc <doc_id> --pages 1-2
```

prints `segid<TAB>original` lines grouped by block (`p1-b2.3` = block p1-b2, segment 3; table cells are
`p1-b5.r1c1`, rows and columns counted from 1). Write a fill file for those pages and apply it:

```json
{"pages": [{"page": 1,
  "skip":  {"p1-b1": "printed page number"},
  "types": {"p1-b2": "section-title"},
  "seg": {
    "p1-b2.1": ["priya mitra", "Dear friend"],
    "p1-b3.1": ["āśā hai ki āp svastha hoṃge.", "I hope you are well.", "optional note"],
    "p1-b3.2": {"tl": "...", "en": "...", "original": "corrected OCR text", "note": "OCR fix: ...",
                "uncertain": true}}}]}
```

```bash
uv run SKILL_DIR/scripts/segment.py apply --work parallax-work --doc <doc_id> fills/p001-002.json
```

Every segment of every non-skipped block needs an entry. `apply` names missing or unknown ids and exits 1
(missing ones are written blank, so `check.py` flags them); fix the fill and apply it again. Work two or three
pages per fill file. A sentence that runs across a page break stays split: end the first part and start the
second with "…" in the translation.

Alternatively, write each page file by hand. Either way the result is
`parallax-work/<doc_id>/translated/page_NNN.json` (same file name as the source page):

```json
{"page": 1, "blocks": [
  {"id": "p1-b1", "type": "section-title", "segments": [
    {"original": "प्रिय मित्र", "transliteration": "priya mitra", "translation": "Dear friend"}]},
  {"id": "p1-b2", "type": "paragraph", "segments": [
    {"original": "आशा है कि आप स्वस्थ होंगे।", "transliteration": "āśā hai ki āp svastha hoṃge.",
     "translation": "I hope you are well."},
    {"original": "...", "transliteration": "...", "translation": "...",
     "uncertain": true, "note": "Smudged word; read as 'mahīne'."}]},
  {"id": "p1-b3", "type": "table", "rows": [
    [{"original": "नाम", "transliteration": "nām", "translation": "Name"},
     {"original": "उम्र", "transliteration": "umra", "translation": "Age"}],
    [{"original": "रमेश", "transliteration": "rameś", "translation": "Ramesh"},
     {"original": "४२", "transliteration": "42", "translation": "42"}]]},
  {"id": "p1-b4", "type": "page-number", "skip": true, "reason": "printed page number"}
]}
```

Rules:
- Every source block id appears exactly once, in source order. Keep its `type`, unless the extraction
  clearly mislabeled it (for example a heading tagged `page-number`): then use the right type and say so in `note`.
- Split each block into segments of one sentence each (one line each for verse, list items, addresses and
  form fields). Segments together must cover the whole block: never summarize, shorten or drop text.
- `original` is the extracted text for that segment. Fix only obvious OCR errors (a broken matra, a stray
  Latin character) and say so in `note`. If you cannot read it confidently, keep it and set `uncertain: true`.
- `translation` is faithful, natural English. Keep names, places and titles; add a short `note` for cultural
  terms, archaic words, or wordplay the English cannot carry. Convert native digits to 0-9.
- Tables: use `rows` (from the source block) with one segment object per cell; leave empty cells as `{}`.
- Use `skip` (with a `reason`) only for running headers/footers, page numbers, and stamps that carry no text.
  Text in English already gets a segment with the English repeated in `transliteration` and `translation`.
- Optionally write `translated/document.json` once per document:
  `{"title": "English title", "title_original": "original title", "language": "Gujarati",
  "summary": "2-4 sentence summary"}`. Set `language` whenever extraction ran without `--lang`
  (Sarvam then reports only "indic").

Working through many pages:
- Do pages in order; write each page file as soon as it is done (so progress survives interruptions).
- With more than about 5 documents or 40 pages, and if the Agent tool is available, hand whole documents to
  subagents in parallel (a few documents each). Give each one: the doc ids, the work folder, the path to
  `references/iast.md`, the JSON format and rules above, and the instruction to run `check.py --doc <id>`
  on its documents before finishing.

### 4. Check

```bash
uv run SKILL_DIR/scripts/check.py --work parallax-work
```

Fix every error it reports (missing blocks, empty fields, Indic letters in the transliteration, broken
characters) and re-run
until `all_done` is true. Review warnings.

### 5. Build

```bash
uv run SKILL_DIR/scripts/build.py --work parallax-work --out parallax-output [--layout stacked|columns]
```

- `stacked` (default): the three lines under each other. `columns`: a three-column table
  (original | IAST | English), better for short lines such as forms, lists and verse.
- `--formats docx` or `--formats pdf` to build only one. `--doc ID` to build one document.
- `--allow-incomplete` builds documents with untranslated pages (only if the user asks).
- The first PDF build downloads Noto fonts (about 5 MB) to `~/.cache/parallax/fonts`.
- In Word the original script uses the "Nirmala UI" font (Windows); Word substitutes a system font if it is
  missing. `--docx-font "Noto Sans Devanagari"` changes it.

### 6. Report

Tell the user: documents and pages processed, output paths, anything that failed or was skipped, and the
segments marked uncertain (count per document). Remind them that translations are machine output.
