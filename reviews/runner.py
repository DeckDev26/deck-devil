"""Runs one review for one Deck row. Owns the DB side; the review service
itself (reviews/services/) never touches the database (CONTRACTS.md).

Mode is explicit (settings.DECK_REVIEW_MODE). A failure is stored as
status=failed with an error_code; it is never silently replaced by the demo
fixture."""
import importlib
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import errors
from .demo_fixture import demo_result
from .models import Deck, ReviewerFeedback

logger = logging.getLogger(__name__)

MAX_FINDINGS = 10


def reviewer_notes_for(deck):
    """Saved human notes for this deck's reviewer, same workspace only.

    Other reviewers' notes are never returned (TESTS.md #5)."""
    rows = ReviewerFeedback.objects.filter(
        reviewer_id=deck.reviewer_id,
        reviewer__workspace_key=deck.workspace_key,
        deck__workspace_key=deck.workspace_key,
    ).order_by("-created_at", "-id")
    return [
        {"id": f"note-{row.id}", "note": row.note, "created_at": row.created_at.isoformat()}
        for row in rows
    ]


def load_public_sources():
    """Raw Markdown of the public KB files; card parsing belongs to the service."""
    kb_dir = settings.PUBLIC_KB_DIR
    if not kb_dir.exists():
        return []
    return [
        {"library": path.stem, "markdown": path.read_text(encoding="utf-8")}
        for path in sorted(kb_dir.glob("*.md"))
    ]


def _looks_like_result(result):
    if not isinstance(result, dict):
        return False
    findings = result.get("findings")
    return (
        result.get("schema_version") == "1"
        and result.get("mode") in ("live", "demo_fixture")
        and isinstance(findings, list)
        and 1 <= len(findings) <= MAX_FINDINGS
        and isinstance(result.get("topline_checks", []), list)
        and isinstance(result.get("warnings", []), list)
    )


def _error_code_for(exc):
    name = type(exc).__name__
    if name == "InvalidDeckError":
        return errors.INVALID_DECK
    if name == "ToplineDataError":
        return errors.TOPLINE_DATA
    return errors.PROVIDER_FAILED


def _run_service(deck):
    try:
        review = importlib.import_module("reviews.services.review")
        topline = importlib.import_module("reviews.services.topline")
    except ImportError:
        logger.warning("Review service not available yet")
        return None, errors.SERVICE_UNAVAILABLE

    try:
        topline_rows = topline.load_topline_csv(settings.TOPLINE_CSV)
        result = review.review_deck(
            pptx_path=deck.private_file.path,
            business_question=deck.business_question,
            reviewer_notes=reviewer_notes_for(deck),
            public_sources=load_public_sources(),
            topline_rows=topline_rows,
        )
    except Exception as exc:  # noqa: BLE001 - every failure becomes a safe state
        # Log the type only: no deck text, prompts or keys in logs.
        logger.warning("Review failed for deck %s: %s", deck.pk, type(exc).__name__)
        return None, _error_code_for(exc)
    return result, None


def run_review(deck):
    """Review a deck that is in 'processing' and store ready/failed."""
    if settings.DECK_REVIEW_MODE == "demo_fixture":
        result, error_code = demo_result(), None
    else:
        result, error_code = _run_service(deck)
        if error_code is None and not _looks_like_result(result):
            result, error_code = None, errors.INVALID_RESULT

    if error_code:
        deck.status = Deck.Status.FAILED
        deck.error_code = error_code
        deck.result = None
    else:
        deck.status = Deck.Status.READY
        deck.error_code = None
        deck.result = result
        deck.reviewed_at = timezone.now()
    deck.save(update_fields=["status", "error_code", "result", "reviewed_at"])
    return deck


def claim_for_retry(deck_id, workspace_key):
    """Flip one failed deck back to processing. Returns False if it was not
    failed (already retrying or ready), so parallel retries cannot run twice."""
    with transaction.atomic():
        updated = Deck.objects.filter(
            pk=deck_id, workspace_key=workspace_key, status=Deck.Status.FAILED
        ).update(status=Deck.Status.PROCESSING, error_code=None)
    return updated == 1
