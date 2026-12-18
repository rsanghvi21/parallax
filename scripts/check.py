# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Report translation progress and validate translated pages in a parallax work dir.

Usage:
  check.py [--work DIR] [--doc DOC_ID] [--todo]

  --todo   only list the pages that still need translating (source page path -> translated page path)

Checks, for every translated page:
  * every source block id appears once (translated, or marked "skip": true with a "reason")
  * every segment has original, transliteration and translation
  * the transliteration contains no Indic-script characters (it must be IAST in Latin letters)
  * the translation contains no Indic-script characters (warning only)
Exit code 0 if all extracted pages are translated and valid, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SCRIPT_RANGES, read_json  # noqa: E402


def has_indic(text: str) -> bool:
    for ch in text or "":
        cp = ord(ch)
        for (lo, hi), *_ in SCRIPT_RANGES:
            if lo <= cp <= hi:
                return True
    return False


def is_trivial(text: str) -> bool:
    """Numbers, punctuation and symbols need no translation."""
    return not any(ch.isalpha() for ch in text or "")


def iter_segments(block: dict):
    for seg in block.get("segments") or []:
        yield seg
    for row in block.get("rows") or []:
        for cell in row:
            if isinstance(cell, dict):
                yield cell


def check_page(src: dict, tr: dict) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    src_ids = [b["id"] for b in src.get("blocks", [])]
    tr_blocks = tr.get("blocks") or []
    tr_ids = [b.get("id") for b in tr_blocks]
    missing = [i for i in src_ids if i not in tr_ids]
    if missing:
        errors.append(f"missing blocks: {', '.join(missing)}")
    dupes = sorted({i for i in tr_ids if tr_ids.count(i) > 1})
    if dupes:
        errors.append(f"duplicate block ids: {', '.join(map(str, dupes))}")
    for b in tr_blocks:
        bid = b.get("id", "?")
        if b.get("skip"):
            if not b.get("reason"):
                warnings.append(f"{bid}: skipped without a reason")
            continue
        segs = list(iter_segments(b))
        if not segs:
            errors.append(f"{bid}: no segments (or rows) given")
            continue
        for n, s in enumerate(segs, 1):
            where = f"{bid} segment {n}"
            orig = (s.get("original") or "").strip()
            translit = (s.get("transliteration") or "").strip()
            transl = (s.get("translation") or "").strip()
            if not orig and not translit and not transl:
                continue  # empty table cell
            if not orig:
                errors.append(f"{where}: empty original")
            for name, val in (("original", orig), ("transliteration", translit), ("translation", transl)):
                if "\ufffd" in val:
                    errors.append(f"{where}: {name} contains a broken character (U+FFFD)")
            if is_trivial(orig):
                continue
            if not translit:
                errors.append(f"{where}: empty transliteration")
            if not transl:
                errors.append(f"{where}: empty translation")
            if has_indic(translit):
                errors.append(f"{where}: transliteration contains Indic script, must be IAST Latin")
            if has_indic(transl):
                warnings.append(f"{where}: translation contains Indic script")
    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", default="parallax-work")
    ap.add_argument("--doc", action="append", help="only this doc id (repeatable)")
    ap.add_argument("--todo", action="store_true")
    args = ap.parse_args()
    work = Path(args.work)
    if not work.is_dir():
        print(f"work dir {work} not found; run extract.py first", file=sys.stderr)
        return 1

    report, ok = [], True
    for ddir in sorted(p for p in work.iterdir() if (p / "meta.json").exists()):
        if args.doc and ddir.name not in args.doc:
            continue
        meta = read_json(ddir / "meta.json")
        entry = {"doc_id": ddir.name, "source": meta.get("source_name"), "status": meta.get("status"),
                 "pages": meta.get("pages"), "translated": 0, "todo": [], "errors": [], "warnings": []}
        if meta.get("status") == "failed":
            entry["errors"].append(f"extraction failed: {meta.get('error')}")
            ok = False
            report.append(entry)
            continue
        for sp in sorted((ddir / "source").glob("page_*.json")):
            tp = ddir / "translated" / sp.name
            if not tp.exists():
                entry["todo"].append({"source": str(sp), "write_to": str(tp)})
                continue
            try:
                tr = read_json(tp)
            except json.JSONDecodeError as e:
                entry["errors"].append(f"{tp.name}: invalid JSON: {e}")
                continue
            errs, warns = check_page(read_json(sp), tr)
            entry["errors"] += [f"{tp.name}: {e}" for e in errs]
            entry["warnings"] += [f"{tp.name}: {w}" for w in warns]
            entry["translated"] += 1
        if entry["todo"] or entry["errors"]:
            ok = False
        report.append(entry)

    if args.todo:
        todo = [t for e in report for t in e["todo"]]
        print(json.dumps({"pages_remaining": len(todo), "todo": todo}, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"all_done": ok, "documents": report}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
