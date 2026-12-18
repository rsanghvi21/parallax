"""Shared helpers for parallax: script detection, font cache, JSON I/O."""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

# Unicode ranges -> (script name, Noto font family, is_rtl)
SCRIPT_RANGES = [
    ((0x0900, 0x097F), "Devanagari", "NotoSansDevanagari", False),
    ((0xA8E0, 0xA8FF), "Devanagari", "NotoSansDevanagari", False),
    ((0x0980, 0x09FF), "Bengali", "NotoSansBengali", False),
    ((0x0A00, 0x0A7F), "Gurmukhi", "NotoSansGurmukhi", False),
    ((0x0A80, 0x0AFF), "Gujarati", "NotoSansGujarati", False),
    ((0x0B00, 0x0B7F), "Oriya", "NotoSansOriya", False),
    ((0x0B80, 0x0BFF), "Tamil", "NotoSansTamil", False),
    ((0x0C00, 0x0C7F), "Telugu", "NotoSansTelugu", False),
    ((0x0C80, 0x0CFF), "Kannada", "NotoSansKannada", False),
    ((0x0D00, 0x0D7F), "Malayalam", "NotoSansMalayalam", False),
    ((0x0600, 0x06FF), "Arabic", "NotoNaskhArabic", True),
    ((0x0750, 0x077F), "Arabic", "NotoNaskhArabic", True),
    ((0xFB50, 0xFDFF), "Arabic", "NotoNaskhArabic", True),
    ((0xFE70, 0xFEFF), "Arabic", "NotoNaskhArabic", True),
    ((0x1C50, 0x1C7F), "OlChiki", "NotoSansOlChiki", False),
    ((0xABC0, 0xABFF), "MeeteiMayek", "NotoSansMeeteiMayek", False),
    ((0xAAE0, 0xAAFF), "MeeteiMayek", "NotoSansMeeteiMayek", False),
]

# HarfBuzz script / language tags for fpdf2 text shaping
HB_SCRIPT = {
    "Devanagari": "deva", "Bengali": "beng", "Gurmukhi": "guru", "Gujarati": "gujr",
    "Oriya": "orya", "Tamil": "taml", "Telugu": "telu", "Kannada": "knda",
    "Malayalam": "mlym", "Arabic": "arab", "OlChiki": "olck", "MeeteiMayek": "mtei",
    "Latin": "latn",
}

FONT_URL = "https://github.com/notofonts/notofonts.github.io/raw/main/fonts/{fam}/hinted/ttf/{fam}-{style}.ttf"
LATIN_FAMILY = "NotoSans"


def detect_script(text: str) -> tuple[str, str, bool]:
    """Return (script, font_family, rtl) for the dominant non-Latin script in text."""
    counts: dict[tuple[str, str, bool], int] = {}
    for ch in text or "":
        cp = ord(ch)
        for (lo, hi), name, fam, rtl in SCRIPT_RANGES:
            if lo <= cp <= hi:
                key = (name, fam, rtl)
                counts[key] = counts.get(key, 0) + 1
                break
    if not counts:
        return ("Latin", LATIN_FAMILY, False)
    return max(counts, key=counts.get)


def font_cache_dir() -> Path:
    base = os.environ.get("PARALLAX_FONT_DIR")
    if base:
        d = Path(base)
    else:
        d = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "parallax" / "fonts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ensure_font(family: str, style: str = "Regular") -> Path:
    """Download a Noto font into the cache on first use and return its path."""
    path = font_cache_dir() / f"{family}-{style}.ttf"
    if path.exists() and path.stat().st_size > 10_000:
        return path
    url = FONT_URL.format(fam=family, style=style)
    tmp = path.with_suffix(".part")
    try:
        urllib.request.urlretrieve(url, tmp)
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"Could not download font {family}-{style} from {url}: {e}\n"
                         f"Download it manually into {font_cache_dir()} or set PARALLAX_FONT_DIR.")
    tmp.replace(path)
    return path


def read_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
