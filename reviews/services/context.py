"""Pick a bounded, relevant context for one review (CONTRACTS.md).

Order: reviewer notes first, then default-KB documents. Documents are split into
"## " sections; the sections that share the most words with the deck and the
business question are kept. Reviewer-guidance docs (checklists, question
triggers) are always included. No embeddings, nothing sent anywhere."""
import re

MAX_REVIEWER_NOTES = 8
MAX_NOTE_CHARS = 1200
MAX_DOCS_PER_LIBRARY = 3
MAX_SECTIONS_PER_DOC = 2
MAX_DOC_CHARS = 2500
MAX_GUIDE_CHARS = 2000
GUIDE_RE = re.compile(r"(checklist|question-triggers|question_triggers)", re.I)
STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "ini", "itu", "atau", "pada", "the",
    "and", "for", "with", "this", "that", "are", "was", "will", "should", "we", "our", "apa",
    "akan", "agar", "lebih", "naik", "turun", "tim", "slide", "deck", "sample", "illustrative",
    "figures", "data", "actual", "not", "all", "from", "than", "more", "per",
}


def _tokens(text):
    return {w for w in re.findall(r"[a-zA-Z]{3,}", (text or "").lower()) if w not in STOPWORDS}


def _sections(text):
    parts = re.split(r"(?m)^(?=## )", text or "")
    return [p.strip() for p in parts if p.strip()]


def _trim(text, limit):
    return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0] + "\n…"


def _best_sections(text, deck_words):
    sections = _sections(text)
    scored = sorted(((len(_tokens(sec) & deck_words), i, sec) for i, sec in enumerate(sections)),
                    key=lambda t: (-t[0], t[1]))
    keep = sorted(scored[:MAX_SECTIONS_PER_DOC], key=lambda t: t[1])   # original order
    return sum(score for score, _, _ in keep), "\n\n".join(sec for _, _, sec in keep)


def select_context(*, business_question, slides, reviewer_notes, public_sources):
    """-> {reviewer_notes, public_sources}. Notes are already scoped to the
    selected reviewer by the caller; this only bounds and ranks."""
    notes = [{**note, "text": note["text"][:MAX_NOTE_CHARS]}
             for note in (reviewer_notes or [])[:MAX_REVIEWER_NOTES]]

    deck_words = _tokens(business_question)
    for slide in slides:
        deck_words |= _tokens(slide.get("title")) | _tokens(slide.get("text"))
        for table in slide.get("tables", []):
            deck_words |= _tokens(" ".join(" ".join(row) for row in table))

    chosen, ranked = [], {}
    for source in public_sources or []:
        text = source.get("text", "")
        if GUIDE_RE.search(source.get("id", "")):
            chosen.append({**source, "text": _trim(text, MAX_GUIDE_CHARS), "kind": "guide"})
            continue
        score, excerpt = _best_sections(text, deck_words)
        if score:
            ranked.setdefault(source.get("library", ""), []).append(
                (score, {**source, "text": _trim(excerpt, MAX_DOC_CHARS), "kind": "reference"}))
    for items in ranked.values():
        items.sort(key=lambda pair: -pair[0])
        chosen += [source for _, source in items[:MAX_DOCS_PER_LIBRARY]]
    return {"reviewer_notes": notes, "public_sources": chosen}
