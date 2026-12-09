"""review_deck: extraction -> deterministic top-line checks -> context ->
AI findings -> validation (CONTRACTS.md). No database access in here."""
from .claims import find_claims
from .context import select_context
from .errors import InvalidProviderResponse
from .pptx_extract import extract_pptx
from .provider import generate_review
from .topline import check_topline_claims, load_topline_rows

CATEGORIES = {"decision", "incrementality", "economics", "topline", "risk", "external"}
PRIORITIES = {"critical", "high", "medium"}
TEXT_FIELDS = ("question", "decision_impact", "evidence_needed")
MAX_FINDINGS = 10
MAX_FIELD_CHARS = 1200


def _keyed_rows(topline_rows):
    if isinstance(topline_rows, dict):
        return topline_rows
    return load_topline_rows(list(topline_rows or []))


def _payload(business_question, extract, checks, context):
    return {
        "business_question": business_question,
        "slides": [
            {"slide_no": s["number"], "title": s["title"], "text": s["text"],
             "tables": s["tables"],
             "charts": [{"title": c["title"], "series": c["series"]} for c in s["charts"]]}
            for s in extract["slides"]
        ],
        "topline_checks": checks,
        "extraction_warnings": extract["warnings"],
        "reviewer_notes": [{"id": n["id"], "text": n["text"], "origin": n.get("origin", "manual"),
                            "presented_on": n.get("presented_on", ""), "session_type": n.get("session_type", "")}
                           for n in context["reviewer_notes"]],
        "public_sources": [{k: s.get(k) for k in ("id", "library", "kind", "title", "as_of", "text")}
                           for s in context["public_sources"]],
    }


def validate_findings(candidate, *, slides, allowed_source_ids):
    """Reject (not repair) anything off-contract: schema, enums, count, and
    slide/source references that are not in the input."""
    if not isinstance(candidate, dict) or not isinstance(candidate.get("findings"), list):
        raise InvalidProviderResponse("findings missing")
    findings = candidate["findings"]
    if not 1 <= len(findings) <= MAX_FINDINGS:
        raise InvalidProviderResponse("finding count out of range")
    slide_text = {s["number"]: f"{s['title']}\n{s['text']}" for s in slides}
    clean, seen_questions = [], set()
    for f in findings:
        if not isinstance(f, dict):
            raise InvalidProviderResponse("finding is not an object")
        if f.get("category") not in CATEGORIES or f.get("priority") not in PRIORITIES:
            raise InvalidProviderResponse("bad category or priority")
        for field in TEXT_FIELDS:
            if not isinstance(f.get(field), str) or not f[field].strip():
                raise InvalidProviderResponse(f"empty {field}")
        anchor, slide_no = f.get("anchor_kind"), f.get("slide_no")
        excerpt = f.get("claim_excerpt")
        if anchor == "slide":
            if not isinstance(slide_no, int) or isinstance(slide_no, bool) or slide_no not in slide_text:
                raise InvalidProviderResponse("unknown slide_no")
        elif anchor == "not_covered":
            slide_no, excerpt = None, None
        else:
            raise InvalidProviderResponse("bad anchor_kind")
        source_ids = f.get("source_ids") or []
        if not isinstance(source_ids, list) or any(s not in allowed_source_ids for s in source_ids):
            raise InvalidProviderResponse("unknown source id")
        question = f["question"].strip()
        if question.lower() in seen_questions:
            continue  # exact duplicate: drop, do not pad
        seen_questions.add(question.lower())
        indonesian = None
        raw_id = f.get("indonesian")
        if raw_id is not None:
            if not isinstance(raw_id, dict) or any(not isinstance(raw_id.get(k), str) for k in TEXT_FIELDS):
                raise InvalidProviderResponse("bad indonesian block")
            indonesian = {k: raw_id[k].strip()[:MAX_FIELD_CHARS] for k in TEXT_FIELDS}
        clean.append({
            "indonesian": indonesian,
            "category": f["category"], "priority": f["priority"],
            "question": question[:MAX_FIELD_CHARS],
            "decision_impact": f["decision_impact"].strip()[:MAX_FIELD_CHARS],
            "evidence_needed": f["evidence_needed"].strip()[:MAX_FIELD_CHARS],
            "anchor_kind": anchor, "slide_no": slide_no,
            "claim_excerpt": (excerpt.strip()[:MAX_FIELD_CHARS] if isinstance(excerpt, str) and excerpt.strip()
                              else None),
            "source_ids": list(dict.fromkeys(source_ids)),
        })
    return clean


def review_deck(*, pptx_path, business_question, reviewer_notes, public_sources, topline_rows,
                provider=None):
    """-> validated review result (schema_version "1", mode "live")."""
    extract = extract_pptx(pptx_path)
    checks = check_topline_claims(find_claims(extract), _keyed_rows(topline_rows))
    context = select_context(business_question=business_question, slides=extract["slides"],
                             reviewer_notes=reviewer_notes, public_sources=public_sources)
    allowed = {n["id"] for n in context["reviewer_notes"]} | {s["id"] for s in context["public_sources"]}

    candidate = generate_review(_payload(business_question, extract, checks, context), provider=provider)
    findings = validate_findings(candidate, slides=extract["slides"], allowed_source_ids=allowed)

    warnings = list(extract["warnings"])
    if not any(s["text"] or s["tables"] or s["charts"] for s in extract["slides"]):
        warnings.append("Deck tidak berisi teks, tabel atau chart yang bisa dibaca.")
    return {
        "schema_version": "1",
        "mode": "live",
        "findings": findings,
        "topline_checks": checks,
        "warnings": warnings,
    }
