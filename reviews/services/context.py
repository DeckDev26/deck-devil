"""Pick a bounded, relevant context for one review (CONTRACTS.md).
Reviewer notes come before public sources; only overlapping cards are kept."""
import re

MAX_REVIEWER_NOTES = 8
MAX_SOURCES_PER_LIBRARY = 3
MAX_NOTE_CHARS = 1200
STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "ini", "itu", "atau", "pada", "the",
    "and", "for", "with", "this", "that", "are", "was", "will", "should", "we", "our", "apa",
    "akan", "agar", "lebih", "naik", "turun", "tim", "slide", "deck",
}


def _tokens(text):
    return {w for w in re.findall(r"[a-zA-Z]{3,}", (text or "").lower()) if w not in STOPWORDS}


def select_context(*, business_question, slides, reviewer_notes, public_sources):
    """-> {reviewer_notes, public_sources}. Notes are already scoped to the
    selected reviewer by the caller; this only bounds and ranks."""
    notes = [
        {**note, "text": note["text"][:MAX_NOTE_CHARS]}
        for note in (reviewer_notes or [])[:MAX_REVIEWER_NOTES]
    ]

    deck_words = _tokens(business_question)
    for slide in slides:
        deck_words |= _tokens(slide["title"]) | _tokens(slide["text"])

    ranked = {}
    for source in public_sources or []:
        card_words = _tokens(" ".join(str(source.get(k, "")) for k in
                                      ("title", "topic", "market", "summary", "implication")))
        score = len(card_words & deck_words)
        if score:
            ranked.setdefault(source.get("library", ""), []).append((score, source))
    chosen = []
    for items in ranked.values():
        items.sort(key=lambda pair: (-pair[0], pair[1].get("published_date", "")), reverse=False)
        chosen += [source for _, source in items[:MAX_SOURCES_PER_LIBRARY]]
    return {"reviewer_notes": notes, "public_sources": chosen}
