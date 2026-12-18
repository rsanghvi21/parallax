# /// script
# requires-python = ">=3.9"
# dependencies = ["python-docx>=1.1", "fpdf2>=2.8", "uharfbuzz>=0.39"]
# ///
"""Build three-layer DOCX and PDF files (original / IAST transliteration / English) from a parallax work dir.

Usage:
  build.py [--work DIR] [--out DIR] [--doc DOC_ID] [--layout stacked|columns]
           [--formats docx,pdf] [--docx-font "Nirmala UI"] [--allow-incomplete]

Reads  <work>/<doc_id>/meta.json, translated/page_NNN.json and optional translated/document.json
Writes <out>/<source-stem>.parallax.docx and .pdf
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HB_SCRIPT, LATIN_FAMILY, detect_script, ensure_font, log, read_json  # noqa: E402

CREDIT = "Text extraction: Sarvam AI. Transliteration (IAST) and English translation: Claude."
LANG_NAMES = {
    "hi-IN": "Hindi", "bn-IN": "Bengali", "ta-IN": "Tamil", "te-IN": "Telugu", "mr-IN": "Marathi",
    "gu-IN": "Gujarati", "kn-IN": "Kannada", "ml-IN": "Malayalam", "od-IN": "Odia", "pa-IN": "Punjabi",
    "as-IN": "Assamese", "brx-IN": "Bodo", "doi-IN": "Dogri", "ks-IN": "Kashmiri", "kok-IN": "Konkani",
    "mai-IN": "Maithili", "mni-IN": "Manipuri", "ne-IN": "Nepali", "sa-IN": "Sanskrit", "sat-IN": "Santali",
    "sd-IN": "Sindhi", "ur-IN": "Urdu", "en-IN": "English", "indic": "auto-detected",
}
HEADING_TYPES = {"heading", "title", "section-title", "section_title", "header-title", "subtitle"}
RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
             "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
             "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
             "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath"]
SMALL_TYPES = {"header", "footer", "page-header", "page-footer", "page-number", "footnote", "caption"}


# ---------------------------------------------------------------- loading

def load_doc(ddir: Path) -> dict:
    meta = read_json(ddir / "meta.json")
    pages = []
    for tp in sorted((ddir / "translated").glob("page_*.json")):
        pages.append(read_json(tp))
    pages.sort(key=lambda p: p.get("page", 0))
    docinfo = {}
    if (ddir / "translated" / "document.json").exists():
        docinfo = read_json(ddir / "translated" / "document.json")
    src_pages = len(list((ddir / "source").glob("page_*.json")))
    return {"meta": meta, "pages": pages, "info": docinfo, "source_pages": src_pages}


def segments(block: dict) -> list[dict]:
    return [s for s in block.get("segments") or [] if any((s.get(k) or "").strip()
            for k in ("original", "transliteration", "translation"))]


def block_kind(block: dict) -> str:
    t = (block.get("type") or "paragraph").lower()
    if block.get("rows"):
        return "table"
    if t in HEADING_TYPES or "title" in t or "heading" in t:
        return "heading"
    if t in SMALL_TYPES:
        return "small"
    return "paragraph"


def doc_script(doc: dict):
    sample = " ".join(s.get("original", "") for p in doc["pages"] for b in p.get("blocks", [])
                      for s in segments(b))[:5000]
    return detect_script(sample)


# ---------------------------------------------------------------- DOCX

def build_docx(doc: dict, out: Path, layout: str, cs_font: str) -> None:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    script, _fam, doc_rtl = doc_script(doc)
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    sec0 = d.sections[0]
    sec_width = sec0.page_width - sec0.left_margin - sec0.right_margin

    def set_run(run, text, size, *, bold=False, italic=False, color=None, indic=False, rtl=False):
        run.text = text
        run.bold, run.italic = bold, italic
        run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor(*color)
        rpr = run._element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.insert(0, fonts)
        if indic:
            fonts.set(qn("w:cs"), cs_font)
            fonts.set(qn("w:ascii"), cs_font)
            fonts.set(qn("w:hAnsi"), cs_font)
            fonts.set(qn("w:hint"), "cs")
            for tag, on in (("w:bCs", bold), ("w:iCs", italic)):
                if on:
                    rpr.append(OxmlElement(tag))
            szcs = OxmlElement("w:szCs")
            szcs.set(qn("w:val"), str(int(size * 2)))
            rpr.append(szcs)
            if rtl:
                rpr.append(OxmlElement("w:rtl"))
            # Word requires rPr children in schema order
            kids = list(rpr)
            for k in kids:
                rpr.remove(k)
            kids.sort(key=lambda e: RPR_ORDER.index(e.tag.split("}")[1])
                      if e.tag.split("}")[1] in RPR_ORDER else len(RPR_ORDER))
            for k in kids:
                rpr.append(k)
        return run

    def para(container, text, size, *, bold=False, italic=False, color=None, indic=False, space_after=2,
             style=None):
        p = container.add_paragraph(style=style) if style else container.add_paragraph()
        rtl = indic and detect_script(text)[2]
        if rtl:
            ppr = p._element.get_or_add_pPr()
            ppr.append(OxmlElement("w:bidi"))
        set_run(p.add_run(), text, size, bold=bold, italic=italic, color=color, indic=indic, rtl=rtl)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.space_before = Pt(0)
        return p

    def fill_cell(cell, seg, kind):
        cell.paragraphs[0]._element.getparent().remove(cell.paragraphs[0]._element)
        add_triplet(cell, seg, kind, compact=True)

    def add_triplet(container, seg, kind, compact=False):
        big = {"heading": 15, "small": 10}.get(kind, 13)
        orig, tl, en = (seg.get(k, "").strip() for k in ("original", "transliteration", "translation"))
        if orig:
            para(container, orig, big - (1 if compact else 0), bold=kind == "heading", indic=True, space_after=1)
        if tl:
            para(container, tl, big - 3, italic=True, color=(0x55, 0x55, 0x55), space_after=1)
        if en:
            para(container, en, big - 2, bold=kind == "heading", space_after=1 if compact else 3)
        if seg.get("uncertain"):
            para(container, "(uncertain reading)", 8.5, italic=True, color=(0xB0, 0x50, 0x00), space_after=1)
        if seg.get("note"):
            para(container, f"Note: {seg['note']}", 8.5, italic=True, color=(0x55, 0x55, 0x55), space_after=1)
        if not compact:
            container.add_paragraph().paragraph_format.space_after = Pt(2)

    def shade(cell, hex_fill):
        tcpr = cell._element.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), hex_fill)
        tcpr.append(shd)

    # title block
    meta, info = doc["meta"], doc["info"]
    d.add_heading(info.get("title") or Path(meta.get("source_name", "document")).stem, level=0)
    if info.get("title_original"):
        para(d, info["title_original"], 14, indic=True)
    lang = LANG_NAMES.get(meta.get("language", ""), meta.get("language", ""))
    if info.get("language"):
        lang = info["language"]
    para(d, f"Source: {meta.get('source_name')}  ·  Language: {lang}  ·  Script: {script}  ·  "
            f"Pages: {len(doc['pages'])}  ·  Generated {dt.date.today().isoformat()}", 9,
         color=(0x55, 0x55, 0x55))
    para(d, CREDIT + " Machine output: check important passages with a fluent reader.", 9,
         italic=True, color=(0x55, 0x55, 0x55))
    if info.get("summary"):
        d.add_heading("Summary", level=2)
        para(d, info["summary"], 11, space_after=6)

    for i, page in enumerate(doc["pages"]):
        if i or info.get("summary"):
            d.add_page_break()
        d.add_heading(f"Page {page.get('page')}", level=1)
        blocks = [b for b in page.get("blocks", []) if not b.get("skip")]
        for b in blocks:
            kind = block_kind(b)
            if kind == "table":
                rows_ = b["rows"]
                ncol = max(len(r) for r in rows_)
                t = d.add_table(rows=len(rows_), cols=ncol)
                t.style = "Table Grid"
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                for ri, r in enumerate(rows_):
                    for ci in range(ncol):
                        cell = t.cell(ri, ci)
                        cell.width = int(sec_width / ncol)
                        seg = r[ci] if ci < len(r) and isinstance(r[ci], dict) else {}
                        fill_cell(cell, seg, "paragraph")
                        if ri == 0:
                            shade(cell, "F2F2F2")
                d.add_paragraph()
            elif layout == "columns":
                t = d.add_table(rows=0, cols=3)
                t.style = "Table Grid"
                for s in segments(b):
                    cells = t.add_row().cells
                    for c, frac in zip(cells, (0.36, 0.30, 0.34)):
                        c.width = int(sec_width * frac)
                    for c in cells:
                        c.paragraphs[0]._element.getparent().remove(c.paragraphs[0]._element)
                    big = {"heading": 14, "small": 9.5}.get(kind, 12)
                    para(cells[0], s.get("original", ""), big, bold=kind == "heading", indic=True)
                    para(cells[1], s.get("transliteration", ""), big - 2, italic=True, color=(0x55, 0x55, 0x55))
                    extra = ""
                    if s.get("uncertain"):
                        extra += " (uncertain reading)"
                    if s.get("note"):
                        extra += f" [Note: {s['note']}]"
                    para(cells[2], s.get("translation", "") + extra, big - 1, bold=kind == "heading")
                d.add_paragraph().paragraph_format.space_after = Pt(0)
            else:
                for s in segments(b):
                    add_triplet(d, s, kind)
                if b.get("note"):
                    para(d, f"Note: {b['note']}", 8.5, italic=True, color=(0x55, 0x55, 0x55))

    # footer with source name
    sec = d.sections[0]
    fp = sec.footer.paragraphs[0]
    fp.text = f"{meta.get('source_name')}  ·  parallax"
    fp.runs[0].font.size = Pt(8)
    out.parent.mkdir(parents=True, exist_ok=True)
    d.save(out)


# ---------------------------------------------------------------- PDF

def build_pdf(doc: dict, out: Path, layout: str) -> None:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    meta, info = doc["meta"], doc["info"]
    script, fam, _ = doc_script(doc)

    class PDF(FPDF):
        def footer(self):
            self.set_y(-12)
            use(self, "latin", "", 8, "Latin")
            self.set_text_color(120)
            self.cell(0, 6, f"{meta.get('source_name')}  ·  {self.page_no()}", align="C")
            self.set_text_color(0)

    pdf = PDF(format="A4")
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("latin", "", ensure_font(LATIN_FAMILY, "Regular"))
    pdf.add_font("latin", "I", ensure_font(LATIN_FAMILY, "Italic"))
    pdf.add_font("latin", "B", ensure_font(LATIN_FAMILY, "Bold"))
    pdf.add_font("latin", "BI", ensure_font(LATIN_FAMILY, "BoldItalic"))
    loaded: set[str] = set()

    def indic_font(text: str) -> tuple[str, str, bool]:
        s, f, rtl = detect_script(text)
        if s == "Latin":
            return "latin", "Latin", False
        name = f.lower()
        if name not in loaded:
            pdf.add_font(name, "", ensure_font(f, "Regular"))
            try:
                pdf.add_font(name, "B", ensure_font(f, "Bold"))
            except SystemExit:
                pass
            loaded.add(name)
        return name, s, rtl

    def use(p, family, style, size, scr, rtl=False):
        if style == "B" and family != "latin" and f"{family}B" not in p.fonts:
            style = ""
        p.set_font(family, style, size)
        p.set_text_shaping(use_shaping_engine=True, script=HB_SCRIPT.get(scr, "latn"),
                           direction="rtl" if rtl else "ltr")

    pdf.set_fallback_fonts(["latin"], exact_match=False)

    def orig_style(text, kind, size):
        fam_, scr, rtl = indic_font(text)
        return fam_, ("B" if kind == "heading" else ""), size, scr, rtl

    def write(text, family, style, size, scr, rtl=False, color=0, w=0, h=None, align="L", dry=False):
        use(pdf, family, style, size, scr, rtl)
        pdf.set_text_color(*((color,) * 3 if isinstance(color, int) else color))
        h = h or size * 0.5
        if rtl and align == "L":
            align = "R"
        r = pdf.multi_cell(w, h, text, align=align, new_x=XPos.LEFT, new_y=YPos.NEXT,
                           dry_run=dry, output="HEIGHT" if dry else "LINES")
        pdf.set_text_color(0)
        return r

    def triplet_parts(seg, kind, compact=False):
        big = {"heading": 15, "small": 10}.get(kind, 13) - (1.5 if compact else 0)
        parts = []
        o, t, e = (seg.get(k, "").strip() for k in ("original", "transliteration", "translation"))
        if o:
            fam_, st_, sz, scr, rtl = orig_style(o, kind, big)
            parts.append((o, fam_, st_, sz, scr, rtl, 0))
        if t:
            parts.append((t, "latin", "I", big - 3, "Latin", False, 90))
        if e:
            parts.append((e, "latin", "B" if kind == "heading" else "", big - 2, "Latin", False, 0))
        if seg.get("uncertain"):
            parts.append(("(uncertain reading)", "latin", "I", 8, "Latin", False, (176, 80, 0)))
        if seg.get("note"):
            parts.append((f"Note: {seg['note']}", "latin", "I", 8, "Latin", False, 90))
        return parts

    def parts_height(parts, w):
        return sum(write(p[0], *p[1:6], w=w, dry=True) + 0.8 for p in parts)

    def draw_parts(parts, x, y, w):
        pdf.set_xy(x, y)
        for p in parts:
            pdf.set_x(x)
            write(p[0], *p[1:6], color=p[6], w=w)
            pdf.set_y(pdf.get_y() + 0.8)

    def draw_row(cells: list[list], widths: list[float], fill=None):
        pad = 1.6
        heights = [parts_height(c, w - 2 * pad) for c, w in zip(cells, widths)]
        h = max(heights + [6]) + 2 * pad
        if pdf.get_y() + h > pdf.page_break_trigger:
            pdf.add_page()
        y0, x = pdf.get_y(), pdf.l_margin
        for c, w in zip(cells, widths):
            if fill:
                pdf.set_fill_color(*fill)
                pdf.rect(x, y0, w, h, style="F")
            pdf.set_draw_color(190)
            pdf.rect(x, y0, w, h)
            draw_parts(c, x + pad, y0 + pad, w - 2 * pad)
            x += w
        pdf.set_xy(pdf.l_margin, y0 + h)

    # ---- title page section
    pdf.add_page()
    title = info.get("title") or Path(meta.get("source_name", "document")).stem
    write(title, "latin", "B", 20, "Latin")
    if info.get("title_original"):
        fam_, scr, rtl = indic_font(info["title_original"])
        write(info["title_original"], fam_, "", 16, scr, rtl)
    pdf.ln(2)
    lang = info.get("language") or LANG_NAMES.get(meta.get("language", ""), meta.get("language", ""))
    write(f"Source: {meta.get('source_name')}  ·  Language: {lang}  ·  Script: {script}  ·  "
          f"Pages: {len(doc['pages'])}  ·  Generated {dt.date.today().isoformat()}", "latin", "", 9, "Latin",
          color=90)
    write(CREDIT + " Machine output: check important passages with a fluent reader.", "latin", "I", 9,
          "Latin", color=90)
    if info.get("summary"):
        pdf.ln(4)
        write("Summary", "latin", "B", 13, "Latin")
        write(info["summary"], "latin", "", 11, "Latin")

    usable = pdf.w - pdf.l_margin - pdf.r_margin
    for i, page in enumerate(doc["pages"]):
        if i or info.get("summary"):
            pdf.add_page()
        else:
            pdf.ln(6)
        write(f"Page {page.get('page')}", "latin", "B", 15, "Latin")
        pdf.set_draw_color(180)
        pdf.line(pdf.l_margin, pdf.get_y() + 1, pdf.w - pdf.r_margin, pdf.get_y() + 1)
        pdf.ln(4)
        if layout == "columns":
            hdr = [[("Original", "latin", "B", 9, "Latin", False, 0)],
                   [("Transliteration (IAST)", "latin", "B", 9, "Latin", False, 0)],
                   [("English", "latin", "B", 9, "Latin", False, 0)]]
            draw_row(hdr, [usable * 0.36, usable * 0.30, usable * 0.34], fill=(242, 242, 242))
        for b in page.get("blocks", []):
            if b.get("skip"):
                continue
            kind = block_kind(b)
            if kind == "table":
                rows = b["rows"]
                ncol = max(len(r) for r in rows)
                widths = [usable / ncol] * ncol
                for ri, r in enumerate(rows):
                    cells = [triplet_parts(r[ci], "paragraph", compact=True)
                             if ci < len(r) and isinstance(r[ci], dict) else [] for ci in range(ncol)]
                    draw_row(cells, widths, fill=(242, 242, 242) if ri == 0 else None)
                pdf.ln(3)
            elif layout == "columns":
                widths = [usable * 0.36, usable * 0.30, usable * 0.34]
                for s in segments(b):
                    parts = triplet_parts(s, kind, compact=True)
                    o = [p for p in parts[:1] if s.get("original")]
                    rest = parts[len(o):]
                    t = [p for p in rest if p[2] == "I" and p[6] == 90 and not p[0].startswith("Note:")][:1]
                    e = [p for p in rest if p not in t]
                    draw_row([o, t, e], widths)
            else:
                for s in segments(b):
                    parts = triplet_parts(s, kind)
                    need = parts_height(parts, usable)
                    if pdf.get_y() + need > pdf.page_break_trigger and need < pdf.eph:
                        pdf.add_page()
                    draw_parts(parts, pdf.l_margin, pdf.get_y(), usable)
                    pdf.ln(2.5)
                if b.get("note"):
                    write(f"Note: {b['note']}", "latin", "I", 8, "Latin", color=90)
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", default="parallax-work")
    ap.add_argument("--out", default="parallax-output")
    ap.add_argument("--doc", action="append", help="only this doc id (repeatable)")
    ap.add_argument("--layout", choices=["stacked", "columns"], default="stacked")
    ap.add_argument("--formats", default="docx,pdf")
    ap.add_argument("--docx-font", default="Nirmala UI",
                    help="font Word uses for the original script (Word substitutes if missing)")
    ap.add_argument("--allow-incomplete", action="store_true",
                    help="build even if some extracted pages have no translation yet")
    args = ap.parse_args()

    work, outdir = Path(args.work), Path(args.out)
    formats = {f.strip().lower() for f in args.formats.split(",") if f.strip()}
    built, skipped = [], []
    for ddir in sorted(p for p in work.iterdir() if (p / "meta.json").exists()):
        if args.doc and ddir.name not in args.doc:
            continue
        doc = load_doc(ddir)
        if doc["meta"].get("status") == "failed":
            skipped.append({"doc_id": ddir.name, "reason": "extraction failed"})
            continue
        if not doc["pages"]:
            skipped.append({"doc_id": ddir.name, "reason": "no translated pages"})
            continue
        if len(doc["pages"]) < doc["source_pages"] and not args.allow_incomplete:
            skipped.append({"doc_id": ddir.name,
                            "reason": f"only {len(doc['pages'])}/{doc['source_pages']} pages translated "
                                      f"(use --allow-incomplete to build anyway)"})
            continue
        outputs = []
        if "docx" in formats:
            p = outdir / f"{ddir.name}.parallax.docx"
            build_docx(doc, p, args.layout, args.docx_font)
            outputs.append(str(p))
        if "pdf" in formats:
            p = outdir / f"{ddir.name}.parallax.pdf"
            build_pdf(doc, p, args.layout)
            outputs.append(str(p))
        log(f"built {ddir.name}: {', '.join(outputs)}")
        built.append({"doc_id": ddir.name, "outputs": outputs})
    print(json.dumps({"built": built, "skipped": skipped}, ensure_ascii=False, indent=2))
    return 0 if built and not skipped else (0 if built else 1)


if __name__ == "__main__":
    sys.exit(main())
