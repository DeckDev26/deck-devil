"""Knowledge base operations (CONTRACTS.md v0.2, "Knowledge bases").

Every change goes through create_version(): versions are immutable, history is
linear, and a manual edit must say which version it started from. Nothing in
here deletes a KB or a version."""
import csv
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import KnowledgeBase, KnowledgeBaseVersion

Kind = KnowledgeBase.Kind
Source = KnowledgeBaseVersion.Source

TOPLINE_SCOPES = {"platform", "live", "video", "external_affiliate"}
TOPLINE_METRICS = {"avg_daily_orders", "avg_daily_gmv", "unique_users"}
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
CARD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
MAX_TEXT = 2000


class KBError(Exception):
    """Validation or state problem, with a message safe to show in the UI."""


class StaleVersionError(KBError):
    pass


# --- Content validation -------------------------------------------------------

def _text(value, field, required=True, limit=MAX_TEXT):
    value = (value or "").strip() if isinstance(value, str) or value is None else str(value)
    if required and not value:
        raise KBError(f"'{field}' wajib diisi.")
    if len(value) > limit:
        raise KBError(f"'{field}' maks. {limit} karakter.")
    return value


def validate_cards(cards):
    clean, seen = [], set()
    for i, card in enumerate(cards or [], start=1):
        card_id = _text(card.get("card_id"), f"card_id #{i}", limit=64).lower()
        if not CARD_ID_RE.match(card_id):
            raise KBError(f"card_id #{i} hanya huruf kecil, angka, - atau _.")
        if card_id in seen:
            raise KBError(f"card_id '{card_id}' dipakai dua kali.")
        seen.add(card_id)
        published = card.get("published_date")
        if isinstance(published, date):
            published = published.isoformat()
        published = _text(published, f"published_date #{i}", limit=10)
        try:
            date.fromisoformat(published)
        except ValueError:
            raise KBError(f"published_date #{i} harus YYYY-MM-DD.")
        url = _text(card.get("source_url"), f"source_url #{i}", limit=500)
        if not url.startswith(("https://", "http://")):
            raise KBError(f"source_url #{i} harus link http(s).")
        clean.append({
            "card_id": card_id,
            "title": _text(card.get("title"), f"title #{i}", limit=200),
            "topic": _text(card.get("topic"), f"topic #{i}", required=False, limit=80),
            "market": _text(card.get("market"), f"market #{i}", required=False, limit=80),
            "published_date": published,
            "source_url": url,
            "summary": _text(card.get("summary"), f"summary #{i}"),
            "implication": _text(card.get("implication"), f"implication #{i}", required=False),
        })
    return {"cards": clean}


def validate_topline_rows(rows):
    clean, seen, units = [], set(), {}
    for i, row in enumerate(rows or [], start=1):
        month = _text(row.get("month"), f"month baris {i}", limit=7)
        if not MONTH_RE.match(month):
            raise KBError(f"Baris {i}: month harus YYYY-MM.")
        scope = _text(row.get("scope"), f"scope baris {i}", limit=40)
        metric = _text(row.get("metric"), f"metric baris {i}", limit=40)
        if scope not in TOPLINE_SCOPES:
            raise KBError(f"Baris {i}: scope '{scope}' tidak dikenal.")
        if metric not in TOPLINE_METRICS:
            raise KBError(f"Baris {i}: metric '{metric}' tidak dikenal.")
        try:
            value = Decimal(str(row.get("value", "")).strip())
        except InvalidOperation:
            raise KBError(f"Baris {i}: value harus angka.")
        if not value.is_finite():
            raise KBError(f"Baris {i}: value harus angka.")
        unit = _text(row.get("unit"), f"unit baris {i}", limit=40)
        key = (month, scope, metric)
        if key in seen:
            raise KBError(f"Baris {i}: duplikat {month} {scope} {metric}.")
        seen.add(key)
        if units.setdefault(metric, unit) != unit:
            raise KBError(f"Baris {i}: unit {metric} harus '{units[metric]}'.")
        clean.append({"month": month, "scope": scope, "metric": metric,
                      "value": str(value), "unit": unit})
    clean.sort(key=lambda r: (r["month"], r["scope"], r["metric"]))
    return {"rows": clean}


def validate_reviewer_items(items):
    clean, seen = [], set()
    for i, item in enumerate(items or [], start=1):
        key = _text(item.get("key"), f"key #{i}", limit=64)
        if key in seen:
            raise KBError(f"Item '{key}' dobel.")
        seen.add(key)
        origin = item.get("origin") or "manual"
        if origin not in ("feedback", "manual"):
            raise KBError(f"Item #{i}: origin tidak valid.")
        clean.append({
            "key": key,
            "origin": origin,
            "feedback_id": item.get("feedback_id") if origin == "feedback" else None,
            "text": _text(item.get("text"), f"text #{i}", limit=4000),
            "presented_on": item.get("presented_on") or "",
            "session_type": item.get("session_type") or "",
            "deck_title": item.get("deck_title") or "",
        })
    return {"items": clean}


def validate_content(kind, content):
    content = content or {}
    if kind in KnowledgeBase.PUBLIC_KINDS:
        return validate_cards(content.get("cards"))
    if kind == Kind.TOPLINE:
        return validate_topline_rows(content.get("rows"))
    return validate_reviewer_items(content.get("items"))


def parse_topline_csv_text(text):
    reader = csv.DictReader(line for line in text.splitlines() if line.strip())
    expected = {"month", "scope", "metric", "value", "unit"}
    if not reader.fieldnames or set(reader.fieldnames) != expected:
        raise KBError("Kolom CSV harus: month,scope,metric,value,unit")
    return list(reader)


def topline_rows_to_csv_text(rows):
    lines = ["month,scope,metric,value,unit"]
    lines += [f"{r['month']},{r['scope']},{r['metric']},{r['value']},{r['unit']}" for r in rows]
    return "\n".join(lines)


# --- Versions -----------------------------------------------------------------

def create_version(kb, content, *, source, change_note="", feedback=None,
                   expected_number=None, restored_from_number=None):
    """Validate content, append a new version and make it current."""
    clean = validate_content(kb.kind, content)
    with transaction.atomic():
        locked = KnowledgeBase.objects.select_for_update().get(pk=kb.pk)
        current = locked.version_number
        if expected_number is not None and expected_number != current:
            raise StaleVersionError(
                f"KB sudah berubah ke versi {current} sejak kamu mulai edit. "
                "Buka ulang lalu ulangi perubahanmu."
            )
        version = KnowledgeBaseVersion.objects.create(
            kb=locked, number=current + 1, content=clean, source=source,
            change_note=change_note[:255], feedback=feedback,
            restored_from_number=restored_from_number,
        )
        locked.current_version = version
        locked.save(update_fields=["current_version", "updated_at"])
    kb.refresh_from_db()
    return version


def restore_version(kb, number, *, expected_number=None):
    old = kb.versions.filter(number=number).first()
    if old is None:
        raise KBError("Versi tidak ditemukan.")
    if number == kb.version_number:
        raise KBError("Ini sudah versi yang aktif.")
    return create_version(
        kb, old.content, source=Source.RESTORE, change_note=f"Restore dari v{number}",
        expected_number=expected_number, restored_from_number=number,
    )


def archive(kb, *, typed_name, reason):
    """Deliberately effortful: exact name + reason; default KBs never."""
    if kb.is_default:
        raise KBError("KB default tidak bisa diarsipkan.")
    if kb.is_archived:
        raise KBError("KB ini sudah diarsipkan.")
    if (typed_name or "").strip() != kb.name:
        raise KBError("Nama yang diketik tidak sama persis dengan nama KB.")
    reason = (reason or "").strip()
    if len(reason) < 10:
        raise KBError("Tulis alasan minimal 10 karakter.")
    kb.is_archived = True
    kb.archived_at = timezone.now()
    kb.archive_reason = reason[:2000]
    kb.save(update_fields=["is_archived", "archived_at", "archive_reason", "updated_at"])


def unarchive(kb):
    kb.is_archived = False
    kb.archived_at = None
    kb.save(update_fields=["is_archived", "archived_at", "updated_at"])


# --- Defaults and reviewer KBs ------------------------------------------------

def _seed_topline_rows():
    path = settings.TOPLINE_CSV
    if not path.exists():
        return []
    return parse_topline_csv_text(path.read_text(encoding="utf-8"))


def ensure_default_kbs(workspace_key):
    """The four default KBs always exist (created with version 1 if missing)."""
    existing = {kb.kind: kb for kb in KnowledgeBase.objects.filter(
        workspace_key=workspace_key, kind__in=KnowledgeBase.DEFAULT_KINDS)}
    for kind in KnowledgeBase.DEFAULT_KINDS:
        if kind in existing:
            continue
        with transaction.atomic():
            kb, created = KnowledgeBase.objects.get_or_create(
                workspace_key=workspace_key, kind=kind,
                defaults={"name": Kind(kind).label},
            )
            if created:
                content = ({"rows": _seed_topline_rows()} if kind == Kind.TOPLINE
                           else {"cards": []})
                note = "Seed dari demo/topline.csv" if kind == Kind.TOPLINE else "KB kosong"
                create_version(kb, content, source=Source.SEED, change_note=note)
    return list(KnowledgeBase.objects.filter(
        workspace_key=workspace_key, kind__in=KnowledgeBase.DEFAULT_KINDS))


def _feedback_item(feedback):
    return {
        "key": f"feedback-{feedback.pk}",
        "origin": "feedback",
        "feedback_id": feedback.pk,
        "text": feedback.note,
        "presented_on": feedback.presented_on.isoformat(),
        "session_type": feedback.session_type,
        "deck_title": feedback.deck.title,
    }


def reviewer_kb(reviewer, create=False):
    kb = KnowledgeBase.objects.filter(reviewer=reviewer).first()
    if kb or not create:
        return kb
    kb, _ = KnowledgeBase.objects.get_or_create(
        reviewer=reviewer,
        defaults={"workspace_key": reviewer.workspace_key, "kind": Kind.REVIEWER,
                  "name": f"KB {reviewer.name}"},
    )
    return kb


def _without_item(items, key):
    return [item for item in items if item["key"] != key]


def sync_feedback(feedback, *, created, previous_reviewer_id=None):
    """Upsert this record into its reviewer's KB as a new version.

    The reviewer's first record creates their KB. If an edit moved the record
    to another reviewer, the old reviewer's KB drops the item (new version)."""
    key = f"feedback-{feedback.pk}"
    source = Source.FEEDBACK_CREATED if created else Source.FEEDBACK_EDITED

    if previous_reviewer_id and previous_reviewer_id != feedback.reviewer_id:
        old_kb = KnowledgeBase.objects.filter(reviewer_id=previous_reviewer_id).first()
        if old_kb and any(i["key"] == key for i in old_kb.content.get("items", [])):
            create_version(
                old_kb, {"items": _without_item(old_kb.content.get("items", []), key)},
                source=Source.FEEDBACK_EDITED, feedback=feedback,
                change_note=f"Record #{feedback.pk} dipindah ke reviewer lain",
            )

    kb = reviewer_kb(feedback.reviewer, create=True)
    items = list(kb.content.get("items", []))
    new_item = _feedback_item(feedback)
    replaced = False
    for i, item in enumerate(items):
        if item["key"] == key:
            items[i], replaced = new_item, True
    if not replaced:
        items.insert(0, new_item)
    verb = "ditambahkan" if created else "diubah"
    return create_version(kb, {"items": items}, source=source, feedback=feedback,
                          change_note=f"Record #{feedback.pk} {verb} ({feedback.deck.title})")


# --- Inputs for the review service (CONTRACTS.md) -----------------------------

def public_sources_for(workspace_key):
    ensure_default_kbs(workspace_key)
    sources = []
    for kb in KnowledgeBase.objects.filter(
            workspace_key=workspace_key, kind__in=KnowledgeBase.PUBLIC_KINDS,
            is_archived=False).select_related("current_version"):
        for card in kb.content.get("cards", []):
            sources.append({
                "id": card["card_id"], "library": kb.kind, "title": card["title"],
                "topic": card["topic"], "market": card["market"],
                "published_date": card["published_date"], "url": card["source_url"],
                "summary": card["summary"], "implication": card["implication"],
            })
    return sources


def topline_rows_for(workspace_key):
    ensure_default_kbs(workspace_key)
    kb = KnowledgeBase.objects.get(workspace_key=workspace_key, kind=Kind.TOPLINE)
    return list(kb.content.get("rows", []))


def reviewer_notes_for(deck):
    """Only the deck's reviewer's KB, same workspace, not archived."""
    kb = KnowledgeBase.objects.filter(
        reviewer_id=deck.reviewer_id, workspace_key=deck.workspace_key, is_archived=False,
    ).select_related("current_version").first()
    if not kb:
        return []
    return [
        {"id": f"note-{item['key']}", "text": item["text"],
         "presented_on": item["presented_on"], "session_type": item["session_type"],
         "deck_title": item["deck_title"]}
        for item in kb.content.get("items", [])
    ]
