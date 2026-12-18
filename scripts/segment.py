# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Split extracted pages into sentence segments, and merge Claude's transliterations back in.

Claude never retypes the original text: this script cuts each source block into segments with stable ids,
Claude writes only the transliteration and translation for each id, and `apply` assembles the full
translated/page_NNN.json that check.py and build.py read.

Show segments to translate:
  segment.py show --work DIR --doc DOC_ID --pages 1-3

Merge a fill file (JSON) into translated pages:
  segment.py apply --work DIR --doc DOC_ID FILL.json [FILL2.json ...]

Fill file format (one file may hold several pages):
  {"pages": [
    {"page": 1,
     "types": {"p1-b1": "section-title"},          # optional: correct a mislabeled block type
     "skip":  {"p1-b6": "running header"},           # optional: blocks to leave out, with a reason
     "seg": {
       "p1-b1.1": ["bhāvvaṃdanā", "Homage"],
       "p1-b2.1": {"tl": "...", "en": "...", "note": "...", "uncertain": true,
                   "original": "corrected original text, only to fix a clear OCR error"},
       "p1-b3.r1c2": ["vilai", "Price"]              # table cell: row 1, column 2
     }}
  ]}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import read_json, write_json  # noqa: E402

SENT_END = re.compile(r"(?<=[.?!।॥])[\"'’”)\]]*\s+")
_NUM = r"[0-9\u0966-\u096F\u0AE6-\u0AEF\u09E6-\u09EF\u0BE6-\u0BEF\u0C66-\u0C6F\u0CE6-\u0CEF\u0D66-\u0D6F\u0A66-\u0A6F\u0B66-\u0B6F]"
ITEM_START = re.compile(rf"\s*(\(\s*{_NUM}+\s*\)|{_NUM}+\s*[).]|[•\-–*])\s")
LONE_MARKER = re.compile(rf"\(?\s*{_NUM}{{1,3}}\s*[.)]")  # "૨." on its own: a list number, not a sentence
ITEM_SPLIT = re.compile(rf"\s(?=\(\s*{_NUM}+\s*\)\s|{_NUM}+\s*\)\s|•\s)")
LIST_TYPES = ("list", "ordered", "bullet", "verse", "poem", "address", "signature", "form", "key-value")


def split_block(block: dict) -> list[tuple[str, str]]:
    """Return [(segment_id, original_text)] for one source block."""
    bid = block["id"]
    if block.get("rows"):
        out = []
        for r, row in enumerate(block["rows"], 1):
            for c, cell in enumerate(row, 1):
                if (cell or "").strip():
                    out.append((f"{bid}.r{r}c{c}", cell.strip()))
        return out
    text = block.get("text", "").strip()
    kind = (block.get("type") or "").lower()
    pieces: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        lines = [ln.strip() for ln in para.split("\n") if ln.strip()]
        if not lines:
            continue
        avg = sum(len(ln) for ln in lines) / len(lines)
        is_list = any(t in kind for t in LIST_TYPES)
        if is_list and not all(ITEM_START.match(ln) for ln in lines):
            # wrapped list: rejoin the lines, then cut at item markers like (2), 3), 4.
            joined = re.sub(r"\s+", " ", " ".join(lines))
            pieces += [p.strip() for p in ITEM_SPLIT.split(joined) if p.strip()]
        elif is_list or (len(lines) > 1 and avg < 30):
            pieces += lines
        else:
            joined = " ".join(lines)
            joined = re.sub(r"\s+", " ", joined)
            pieces += [s.strip() for s in SENT_END_split(joined) if s.strip()]
    return [(f"{bid}.{i}", p) for i, p in enumerate(pieces, 1)]


def SENT_END_split(text: str) -> list[str]:  # noqa: N802
    out, start = [], 0
    for m in SENT_END.finditer(text):
        if LONE_MARKER.fullmatch(text[start:m.end()].strip()):
            continue  # keep a list number with the sentence that follows it
        out.append(text[start:m.end()].strip())
        start = m.end()
    out.append(text[start:])
    return out


def parse_pages(spec: str | None, available: list[int]) -> list[int]:
    if not spec:
        return available
    pages: set[int] = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            pages.update(range(int(a), int(b) + 1))
        else:
            pages.add(int(part))
    return [p for p in available if p in pages]


def source_pages(ddir: Path) -> dict[int, Path]:
    return {int(p.stem.split("_")[1]): p for p in sorted((ddir / "source").glob("page_*.json"))}


def cmd_show(ddir: Path, spec: str | None, untranslated_only: bool) -> None:
    pages = source_pages(ddir)
    for n in parse_pages(spec, sorted(pages)):
        if untranslated_only and (ddir / "translated" / f"page_{n:03d}.json").exists():
            continue
        src = read_json(pages[n])
        print(f"=== page {n}")
        for b in src["blocks"]:
            print(f"--- {b['id']} [{b.get('type')}]")
            for sid, text in split_block(b):
                print(f"{sid}\t{text}")


def cmd_apply(ddir: Path, fills: list[Path]) -> int:
    pages = source_pages(ddir)
    problems = 0
    for fp in fills:
        data = read_json(fp)
        for pg in data.get("pages", [data] if "page" in data else []):
            n = int(pg["page"])
            if n not in pages:
                print(f"{fp.name}: page {n} has no source page", file=sys.stderr)
                problems += 1
                continue
            src = read_json(pages[n])
            seg = pg.get("seg", {})
            types, skips = pg.get("types", {}), pg.get("skip", {})
            used, blocks = set(), []
            for b in src["blocks"]:
                bid = b["id"]
                btype = types.get(bid, b.get("type", "paragraph"))
                if bid in skips:
                    blocks.append({"id": bid, "type": btype, "skip": True, "reason": skips[bid]})
                    continue
                parts = split_block(b)
                missing = [sid for sid, _ in parts if sid not in seg]
                if missing:
                    print(f"page {n}: no fill for {', '.join(missing)}", file=sys.stderr)
                    problems += len(missing)

                def entry(sid, original):
                    v = seg.get(sid)
                    used.add(sid)
                    if v is None:
                        return {"original": original, "transliteration": "", "translation": ""}
                    if isinstance(v, list):
                        v = {"tl": v[0] if len(v) > 0 else "", "en": v[1] if len(v) > 1 else "",
                             "note": v[2] if len(v) > 2 else None}
                    e = {"original": v.get("original") or original, "transliteration": v.get("tl", ""),
                         "translation": v.get("en", "")}
                    if v.get("note"):
                        e["note"] = v["note"]
                    if v.get("uncertain"):
                        e["uncertain"] = True
                    return e

                if b.get("rows"):
                    rows = []
                    for r, row in enumerate(b["rows"], 1):
                        rows.append([entry(f"{bid}.r{r}c{c}", cell.strip()) if (cell or "").strip() else {}
                                     for c, cell in enumerate(row, 1)])
                    blocks.append({"id": bid, "type": "table", "rows": rows})
                else:
                    blocks.append({"id": bid, "type": btype,
                                   "segments": [entry(sid, text) for sid, text in parts]})
            extra = sorted(set(seg) - used)
            if extra:
                print(f"page {n}: unknown segment ids ignored: {', '.join(extra)}", file=sys.stderr)
                problems += len(extra)
            out = ddir / "translated" / f"page_{n:03d}.json"
            write_json(out, {"page": n, "blocks": blocks})
            print(f"wrote {out}")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--work", default="parallax-work")
    s.add_argument("--doc", required=True)
    s.add_argument("--pages", help="e.g. 1-3,7")
    s.add_argument("--todo", action="store_true", help="only pages without a translated file")
    a = sub.add_parser("apply")
    a.add_argument("--work", default="parallax-work")
    a.add_argument("--doc", required=True)
    a.add_argument("fills", nargs="+", type=Path)
    args = ap.parse_args()
    ddir = Path(args.work) / args.doc
    if not (ddir / "meta.json").exists():
        print(f"{ddir} is not an extracted document", file=sys.stderr)
        return 1
    if args.cmd == "show":
        cmd_show(ddir, args.pages, args.todo)
        return 0
    return cmd_apply(ddir, args.fills)


if __name__ == "__main__":
    sys.exit(main())
