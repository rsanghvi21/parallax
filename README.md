# parallax

A Claude skill that turns scanned PDFs and photos in Indian languages into Word and PDF files with three
parallel layers for every sentence:

```
प्रिय मित्र, आशा है कि आप स्वस्थ होंगे।        ← original script
priya mitra, āśā hai ki āp svastha hoṃge.      ← IAST transliteration
Dear friend, I hope you are well.              ← English translation
```

- **Text extraction:** [Sarvam AI Document Intelligence](https://docs.sarvam.ai) (handles printed and
  handwritten Indic text, tables, and multi-page PDFs).
- **Transliteration and translation:** Claude, following strict IAST rules for each script
  ([references/iast.md](references/iast.md)).
- **Bulk-friendly:** point it at a folder; extraction runs in parallel, is resumable, and long PDFs are
  chunked automatically.

Supported languages: Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Odia, Punjabi,
Assamese, Urdu, Sanskrit, Nepali, Konkani, Maithili, Manipuri, Santali, Sindhi, Kashmiri, Dogri, Bodo.
Translation is into English only.

## Install

```bash
git clone https://github.com/rsanghvi21/parallax ~/.claude/skills/parallax
```

Requirements:
- [uv](https://docs.astral.sh/uv/) (recommended: scripts install their own dependencies), or Python 3.9+
  with `pip install -r ~/.claude/skills/parallax/requirements.txt`
- A Sarvam AI API key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai):

```bash
export SARVAM_API_KEY=your-key        # or put SARVAM_API_KEY=your-key in a .env file in your working folder
```

## Use

In Claude Code, from the folder with your documents:

> Translate all the scans in ./letters (they're Gujarati, handwritten) with parallax

Claude extracts the text, writes the transliteration and translation page by page, checks its work, and
builds `parallax-output/<name>.parallax.docx` and `.pdf`.

Ask for the **columns** layout (original | IAST | English side by side) for forms, lists or poetry.

## Scripts

You can also run the steps yourself:

```bash
uv run scripts/extract.py ./scans --lang hi-IN            # Sarvam OCR -> parallax-work/<doc>/source/
uv run scripts/check.py --todo                            # pages still to translate
uv run scripts/segment.py show --doc <doc> --pages 1-2    # sentences to translate, with ids
uv run scripts/segment.py apply --doc <doc> fill.json     # fill file -> translated/page_NNN.json (see SKILL.md)
uv run scripts/check.py                                   # validate
uv run scripts/build.py --layout stacked                  # -> parallax-output/*.docx, *.pdf
```

PDFs embed Noto fonts (downloaded once to `~/.cache/parallax/fonts`) and are shaped with HarfBuzz, so
conjuncts and vowel signs render correctly in every script, including right-to-left Urdu.

## Notes

- Translations and transliterations are machine-generated. Check anything important with a fluent reader.
- Documents you process are sent to Sarvam AI for text extraction (retained on their side for 8 days
  per their docs) and to Claude for translation.

## License

MIT
