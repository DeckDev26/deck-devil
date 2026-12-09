"""Read the safe KB folder (kb-deck-devil-synthetic/) into KB content dicts.

Pure functions: no models, no database. Used by the seed data migration and by
reviews.kb.ensure_default_kbs. Never point this at the internal master folder."""
import csv
import re
from pathlib import Path

# Default KB kind -> folder (or file) inside the safe KB root.
DEFAULT_SOURCES = {
    "macro": "macro-kb",
    "shopee": "shopee-kb",
    "content": "content-creator-kb",
    "competitor": "competitor-tiktok-kb",
    "topline": "topline-kb/topline_monthly.csv",
}
DEFAULT_NAMES = {
    "macro": "Makro ekonomi",
    "shopee": "Shopee KB",
    "content": "Content & Creator KB",
    "competitor": "Competitor KB",
    "topline": "Topline numbers",
}
MAX_DOC_CHARS = 60_000
FRONT_MATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def _front_matter(text):
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t", "-")):
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, text[match.end():]


def _first_heading(body):
    match = re.search(r"^#\s+(.+)$", body, re.M)
    return match.group(1).strip() if match else ""


def _as_of(meta, body):
    for key in ("as_of", "captured", "article_date", "downloaded"):
        if meta.get(key):
            return meta[key]
    match = re.search(r"\*\*As of:\*\*\s*([^\n.]+)", body)
    return match.group(1).strip() if match else ""


def load_docs(folder):
    """Markdown files of one KB folder -> {"docs": [...]}, sorted by path."""
    folder = Path(folder)
    docs = []
    for path in sorted(folder.rglob("*.md")):
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        meta, body = _front_matter(text)
        doc_id = f"{folder.name}/{path.relative_to(folder).with_suffix('').as_posix()}"
        docs.append({
            "doc_id": doc_id,
            "title": (meta.get("title") or _first_heading(body) or path.stem)[:200],
            "as_of": _as_of(meta, body)[:40],
            "source": (meta.get("source") or meta.get("url") or meta.get("source_file") or "")[:500],
            "body": body.strip()[:MAX_DOC_CHARS],
        })
    return {"docs": docs}


def load_topline(csv_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        return {"rows": [dict(row) for row in csv.DictReader(handle)]}


def load_default_content(root, kind):
    """Content dict for one default KB kind, or None if the source is missing."""
    path = Path(root) / DEFAULT_SOURCES[kind]
    if not path.exists():
        return None
    return load_topline(path) if kind == "topline" else load_docs(path)
