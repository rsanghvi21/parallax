# /// script
# requires-python = ">=3.9"
# dependencies = ["sarvamai>=0.1.51", "pypdf>=4", "pillow>=10"]
# ///
"""Bulk-extract text from Indic-language PDFs and images with Sarvam AI Document Intelligence.

For every input file this writes:
  <work>/<doc_id>/meta.json            file info, language, page count, job ids, status
  <work>/<doc_id>/source/page_NNN.json  blocks of extracted text for each page, in reading order
  <work>/<doc_id>/raw/                  raw Sarvam responses (for debugging)

Files that were already extracted are skipped, so the command can be re-run after a failure.

Usage:
  extract.py INPUT [INPUT ...] [--work DIR] [--lang hi-IN] [--content-type printed|handwritten|mixed]
             [--workers 4] [--force]
INPUT can be a file or a folder (searched recursively).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import html.parser
import io
import json
import os
import re
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log, read_json, write_json  # noqa: E402

DIRECT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg", ".tif": "image/tiff", ".tiff": "image/tiff"}
CONVERT_TYPES = {".webp", ".bmp", ".gif", ".heic", ".heif"}
MAX_PAGES_PER_JOB = 20
POLL_SECONDS = 5
JOB_TIMEOUT = 30 * 60

LANG_ALIASES = {
    "hindi": "hi-IN", "bengali": "bn-IN", "bangla": "bn-IN", "tamil": "ta-IN", "telugu": "te-IN",
    "marathi": "mr-IN", "gujarati": "gu-IN", "kannada": "kn-IN", "malayalam": "ml-IN",
    "odia": "od-IN", "oriya": "od-IN", "punjabi": "pa-IN", "assamese": "as-IN", "bodo": "brx-IN",
    "dogri": "doi-IN", "kashmiri": "ks-IN", "konkani": "kok-IN", "maithili": "mai-IN",
    "manipuri": "mni-IN", "meitei": "mni-IN", "nepali": "ne-IN", "sanskrit": "sa-IN",
    "santali": "sat-IN", "sindhi": "sd-IN", "urdu": "ur-IN", "english": "en-IN", "auto": "indic",
}


def normalize_lang(lang: str | None) -> str:
    if not lang:
        return "indic"
    return LANG_ALIASES.get(lang.strip().lower(), lang.strip())


def load_dotenv() -> None:
    for p in (Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"):
        if p.exists():
            for line in p.read_text().splitlines():
                m = re.match(r"\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)\s*$", line)
                if m and m.group(1) not in os.environ:
                    os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


def collect_inputs(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.is_file() and not f.name.startswith(".")
                            and f.suffix.lower() in DIRECT_TYPES.keys() | CONVERT_TYPES)
        elif p.is_file():
            files.append(p)
        else:
            log(f"warning: {p} does not exist, skipping")
    seen, out = set(), []
    for f in files:
        r = f.resolve()
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def doc_id_for(path: Path, taken: set[str]) -> str:
    base = re.sub(r"[^\w\-]+", "_", path.stem, flags=re.UNICODE).strip("_") or "document"
    did = base
    if did in taken:
        did = f"{base}-{hashlib.sha1(str(path).encode()).hexdigest()[:6]}"
    taken.add(did)
    return did


class _TableParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append("\n")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append(re.sub(r"[ \t]+", " ", "".join(self._cell)).strip())
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def html_table_rows(text: str) -> list[list[str]] | None:
    if "<t" not in (text or ""):
        return None
    p = _TableParser()
    p.feed(text)
    rows = [r for r in p.rows if any(c for c in r)]
    return rows or None


def prepare_uploads(path: Path, tmpdir: Path) -> list[tuple[Path, int]]:
    """Return a list of (file_to_upload, first_page_number) chunks for one input file."""
    ext = path.suffix.lower()
    if ext in CONVERT_TYPES:
        from PIL import Image
        out = tmpdir / f"{path.stem}.png"
        with Image.open(path) as im:
            im.convert("RGB").save(out, "PNG")
        return [(out, 1)]
    if ext != ".pdf":
        return [(path, 1)]
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(str(path))
    n = len(reader.pages)
    if n <= MAX_PAGES_PER_JOB:
        return [(path, 1)]
    chunks = []
    for start in range(0, n, MAX_PAGES_PER_JOB):
        w = PdfWriter()
        for i in range(start, min(start + MAX_PAGES_PER_JOB, n)):
            w.add_page(reader.pages[i])
        out = tmpdir / f"{path.stem}.p{start + 1:04d}.pdf"
        with open(out, "wb") as f:
            w.write(f)
        chunks.append((out, start + 1))
    return chunks


def _with_retries(fn, what: str, attempts: int = 5):
    delay = 5.0
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            status = getattr(e, "status_code", None)
            retryable = status in (408, 409, 425, 429, 500, 502, 503, 504) or status is None
            if not retryable or i == attempts - 1:
                raise
            body = getattr(e, "body", "")
            log(f"  {what}: {status or type(e).__name__} {str(body)[:200]}; retrying in {delay:.0f}s")
            time.sleep(delay)
            delay = min(delay * 2, 60)


def _to_dict(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "dict"):
        return obj.dict()
    return obj


def run_job(client, upload: Path, lang: str, content_type: str | None, raw_dir: Path, tag: str) -> dict:
    mime = DIRECT_TYPES.get(upload.suffix.lower(), "application/octet-stream")
    key = hashlib.sha256(upload.read_bytes()).hexdigest()[:32] + f"-{lang}-{content_type or 'auto'}"

    def submit():
        with open(upload, "rb") as f:
            kwargs = dict(file=[(upload.name, f, mime)], language=lang, output_format="json",
                          idempotency_key=key)
            if content_type:
                kwargs["content_type"] = content_type
            return client.doc_ai.parse(**kwargs)

    job = _with_retries(submit, f"{tag} submit")
    job_id = job.job_id
    log(f"  {tag}: job {job_id} submitted")
    t0 = time.time()
    while True:
        st = _with_retries(lambda: client.doc_ai.get_status(job_id=job_id), f"{tag} status")
        if st.status in ("completed", "partially_completed", "failed", "rejected"):
            break
        if time.time() - t0 > JOB_TIMEOUT:
            raise RuntimeError(f"job {job_id} timed out after {JOB_TIMEOUT}s (last status {st.status})")
        time.sleep(POLL_SECONDS)
    write_json(raw_dir / f"{tag}.status.json", _to_dict(st))
    if st.status in ("failed", "rejected"):
        raise RuntimeError(f"job {job_id} {st.status}: {json.dumps(_to_dict(st))[:500]}")

    results = None
    try:
        res = _with_retries(lambda: client.doc_ai.get_results(job_id=job_id), f"{tag} results")
        results = _to_dict(res)
    except Exception as e:  # noqa: BLE001
        log(f"  {tag}: get_results failed ({e}); falling back to ZIP download")
    if not results or not results.get("documents"):
        dl = _with_retries(lambda: client.doc_ai.get_download_url(job_id=job_id), f"{tag} download-url")
        data = urllib.request.urlopen(dl.url, timeout=300).read()
        (raw_dir / f"{tag}.zip").write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if n.endswith(".json") and not n.endswith("manifest.json")]
            if not names:
                raise RuntimeError(f"job {job_id}: no JSON in output ZIP ({z.namelist()})")
            results = json.loads(z.read(names[0]).decode("utf-8"))
    write_json(raw_dir / f"{tag}.results.json", results)
    return {"job_id": job_id, "status": st.status, "results": results}


def pages_from_results(results: dict) -> list[dict]:
    """Normalize Sarvam results into [{'page': n, 'status': s, 'blocks': [...]}, ...] (1-based, chunk-local)."""
    docs = results.get("documents") or [results]
    pages = []
    for doc in docs:
        for i, pg in enumerate(doc.get("pages") or [], start=1):
            pages.append({"page": pg.get("page_num") or pg.get("page") or i,
                          "status": pg.get("status"), "blocks": pg.get("blocks") or []})
    return pages


def normalize_blocks(page_no: int, raw_blocks: list[dict]) -> list[dict]:
    raw_blocks = sorted(raw_blocks, key=lambda b: (b.get("reading_order") is None, b.get("reading_order") or 0))
    out = []
    for b in raw_blocks:
        text = (b.get("text") or "").strip()
        if not text:
            continue
        tag = (b.get("layout_tag") or "paragraph").lower()
        block = {"id": f"p{page_no}-b{len(out) + 1}", "type": tag, "text": text}
        conf = b.get("confidence", b.get("score"))
        if conf is not None:
            block["confidence"] = conf
        rows = html_table_rows(text) if "table" in tag or text.lstrip().startswith("<table") else None
        if rows:
            block["type"] = "table"
            block["rows"] = rows
        out.append(block)
    return out


def extract_file(client, path: Path, doc_id: str, work: Path, lang: str, content_type: str | None,
                 force: bool) -> dict:
    ddir = work / doc_id
    meta_path = ddir / "meta.json"
    if meta_path.exists() and not force:
        meta = read_json(meta_path)
        if meta.get("status") in ("extracted", "partial"):
            log(f"skip {path.name}: already extracted ({meta.get('pages')} pages)")
            return meta
    raw_dir = ddir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    meta = {"doc_id": doc_id, "source": str(path), "source_name": path.name, "language": lang,
            "content_type": content_type, "jobs": [], "status": "running"}
    write_json(meta_path, meta)
    log(f"extract {path.name} -> {ddir}")
    failed_pages: list[int] = []
    total = 0
    with tempfile.TemporaryDirectory() as td:
        chunks = prepare_uploads(path, Path(td))
        for n, (upload, first_page) in enumerate(chunks, start=1):
            tag = f"chunk{n:03d}"
            r = run_job(client, upload, lang, content_type, raw_dir, tag)
            meta["jobs"].append({"job_id": r["job_id"], "status": r["status"], "first_page": first_page})
            for pg in pages_from_results(r["results"]):
                page_no = first_page + int(pg["page"]) - 1
                total = max(total, page_no)
                blocks = normalize_blocks(page_no, pg["blocks"])
                if str(pg.get("status") or "").lower() in ("failed", "error", "rejected", "skipped"):
                    failed_pages.append(page_no)
                langs = r["results"].get("documents", [{}])[0].get("language") if r["results"].get("documents") else None
                write_json(ddir / "source" / f"page_{page_no:03d}.json",
                           {"page": page_no, "status": pg.get("status"), "detected_language": langs,
                            "blocks": blocks})
    meta.update(pages=total, failed_pages=failed_pages,
                status="partial" if failed_pages else "extracted",
                extracted_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    write_json(meta_path, meta)
    log(f"done {path.name}: {total} pages" + (f", failed pages {failed_pages}" if failed_pages else ""))
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--work", default="parallax-work")
    ap.add_argument("--lang", default=None, help="Sarvam language code (hi-IN, gu-IN, ...) or name; default auto")
    ap.add_argument("--content-type", choices=["printed", "handwritten", "mixed"], default=None)
    ap.add_argument("--workers", type=int, default=4, help="files processed in parallel")
    ap.add_argument("--force", action="store_true", help="re-extract files already done")
    args = ap.parse_args()

    load_dotenv()
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        log("SARVAM_API_KEY is not set. Get a key at https://dashboard.sarvam.ai and either\n"
            "  export SARVAM_API_KEY=...   or put SARVAM_API_KEY=... in a .env file in this folder.")
        return 2
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=key)

    files = collect_inputs(args.inputs)
    if not files:
        log("no supported input files found (pdf, png, jpg, jpeg, tif, tiff, webp, bmp, gif, heic)")
        return 1
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    lang = normalize_lang(args.lang)
    taken: set[str] = set()
    jobs = [(f, doc_id_for(f, taken)) for f in files]
    log(f"{len(jobs)} file(s), language={lang}, workers={args.workers}, work dir={work}")

    results, errors = [], []
    with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = {ex.submit(extract_file, client, f, d, work, lang, args.content_type, args.force): (f, d)
                for f, d in jobs}
        for fut in cf.as_completed(futs):
            f, d = futs[fut]
            try:
                results.append(fut.result())
            except Exception as e:  # noqa: BLE001
                errors.append((f, str(e)))
                write_json(work / d / "meta.json", {"doc_id": d, "source": str(f), "source_name": f.name,
                                                     "language": lang, "status": "failed", "error": str(e)})
                log(f"FAILED {f.name}: {e}")
    summary = {"work": str(work), "documents": [
        {"doc_id": m["doc_id"], "source": m["source_name"], "pages": m.get("pages"),
         "status": m.get("status"), "failed_pages": m.get("failed_pages", [])} for m in results],
        "errors": [{"source": str(f), "error": e} for f, e in errors]}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
