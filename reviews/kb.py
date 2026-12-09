"""Knowledge base operations (CONTRACTS.md v0.2, "Knowledge bases").

Every change goes through create_version(): versions are immutable, history is
linear, and a manual edit must say which version it started from. Nothing in
here deletes a KB or a version."""
import csv
import re
from decimal import Decimal, InvalidOperation

from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .kb_loader import DEFAULT_NAMES, DEFAULT_SOURCES, load_default_content
from .models import KnowledgeBase, KnowledgeBaseVersion

Kind = KnowledgeBase.Kind
Source = KnowledgeBaseVersion.Source

TOPLINE_SCOPES = {"platform", "live", "video", "external_affiliate"}
TOPLINE_METRICS = {"avg_daily_orders", "avg_daily_gmv", "unique_users"}
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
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


MAX_DOC_BODY = 60_000
DOC_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_./-]{1,159}$")


def validate_docs(docs):
    clean, seen = [], set()
    for i, doc in enumerate(docs or [], start=1):
        doc_id = _text(doc.get("doc_id"), f"doc_id #{i}", limit=160).lower()
        if not DOC_ID_RE.match(doc_id):
            raise KBError(f"doc_id #{i} hanya huruf kecil, angka, /, ., - atau _.")
        if doc_id in seen:
            raise KBError(f"doc_id '{doc_id}' dipakai dua kali.")
        seen.add(doc_id)
        clean.append({
            "doc_id": doc_id,
            "title": _text(doc.get("title"), f"title #{i}", limit=200),
            "as_of": _text(doc.get("as_of"), f"as_of #{i}", required=False, limit=40),
            "source": _text(doc.get("source"), f"source #{i}", required=False, limit=500),
            "body": _text(doc.get("body"), f"body #{i}", limit=MAX_DOC_BODY),
        })
    return {"docs": clean}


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
        if origin not in ("feedback", "manual", "flag"):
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
    if kind in KnowledgeBase.DOC_KINDS:
        return validate_docs(content.get("docs"))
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
        kb, old.content, source=Source.RESTORE, change_note=f"Memulihkan v{number}",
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

def seed_default_kbs(workspace_key, root=None):
    """Create the 5 default KBs, or add a new "seed" version when the safe KB
    folder differs from the current version. Never touches reviewer KBs and
    never deletes anything. Returns {kind: "created"|"updated"|"unchanged"|"missing"}."""
    root = Path(root or settings.DEFAULT_KB_DIR)
    report = {}
    for kind in KnowledgeBase.DEFAULT_KINDS:
        raw = load_default_content(root, kind)
        with transaction.atomic():
            kb, created = KnowledgeBase.objects.get_or_create(
                workspace_key=workspace_key, kind=kind,
                defaults={"name": DEFAULT_NAMES[kind]},
            )
            if raw is None:
                if created:
                    create_version(kb, {}, source=Source.SEED, change_note="Sumber KB belum ada")
                report[kind] = "missing"
                continue
            content = validate_content(kind, raw)
            if not created and kb.content == content:
                report[kind] = "unchanged"
                continue
            create_version(kb, content, source=Source.SEED,
                           change_note=f"Impor dari {root.name}/{DEFAULT_SOURCES[kind]}")
            report[kind] = "created" if created else "updated"
    return report


def ensure_default_kbs(workspace_key):
    """The five default KBs always exist (seeded on first use if migrate did not)."""
    have = set(KnowledgeBase.objects.filter(
        workspace_key=workspace_key, kind__in=KnowledgeBase.DEFAULT_KINDS
    ).values_list("kind", flat=True))
    if len(have) < len(KnowledgeBase.DEFAULT_KINDS):
        seed_default_kbs(workspace_key)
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
    """Every document of the non-archived document KBs; the service ranks and
    trims them (CONTRACTS.md)."""
    ensure_default_kbs(workspace_key)
    sources = []
    for kb in KnowledgeBase.objects.filter(
            workspace_key=workspace_key, kind__in=KnowledgeBase.DOC_KINDS,
            is_archived=False).select_related("current_version"):
        for doc in kb.content.get("docs", []):
            sources.append({
                "id": doc["doc_id"], "library": kb.kind, "title": doc["title"],
                "as_of": doc["as_of"], "source": doc["source"], "text": doc["body"],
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
        {"id": f"note-{item['key']}", "text": item["text"], "origin": item.get("origin", "manual"),
         "presented_on": item["presented_on"], "session_type": item["session_type"],
         "deck_title": item["deck_title"]}
        for item in kb.content.get("items", [])
    ]


# --- Per-content edits (one document or one reviewer note at a time) ----------

def _entries(kb):
    """(list key, id field) of the editable entries of this KB."""
    return ("docs", "doc_id") if kb.is_public else ("items", "key")


def get_entry(kb, entry_id):
    list_key, id_key = _entries(kb)
    return next((e for e in kb.content.get(list_key, []) if e[id_key] == entry_id), None)


def upsert_entry(kb, entry, *, expected_number, note):
    """Add or replace one document/note; everything else stays as it is."""
    list_key, id_key = _entries(kb)
    entries = list(kb.content.get(list_key, []))
    for i, existing in enumerate(entries):
        if existing[id_key] == entry[id_key]:
            entries[i] = {**existing, **entry}
            break
    else:
        entries.append(entry) if list_key == "docs" else entries.insert(0, entry)
    return create_version(kb, {list_key: entries}, source=Source.MANUAL_EDIT,
                          change_note=note, expected_number=expected_number)


def remove_entry(kb, entry_id, *, expected_number, note):
    list_key, id_key = _entries(kb)
    entries = [e for e in kb.content.get(list_key, []) if e[id_key] != entry_id]
    if len(entries) == len(kb.content.get(list_key, [])):
        raise KBError("Konten ini sudah tidak ada di versi aktif.")
    return create_version(kb, {list_key: entries}, source=Source.MANUAL_EDIT,
                          change_note=note, expected_number=expected_number)


def change_summary(before, after):
    """Human summary of what changed between two content dicts."""
    if "rows" in after or "rows" in before:
        b = {(r["month"], r["scope"], r["metric"]): r["value"] for r in before.get("rows", [])}
        a = {(r["month"], r["scope"], r["metric"]): r["value"] for r in after.get("rows", [])}
        changed = sum(1 for k in a.keys() & b.keys() if a[k] != b[k])
        parts = [f"{n} {label}" for n, label in ((len(a.keys() - b.keys()), "rows added"),
                                                  (len(b.keys() - a.keys()), "rows removed"),
                                                  (changed, "rows changed")) if n]
        return {"added": [], "removed": [], "edited": [], "text": ", ".join(parts) or "No row changes"}
    list_key, id_key, label = (("docs", "doc_id", "title") if "docs" in after or "docs" in before
                               else ("items", "key", "text"))
    b = {e[id_key]: e for e in before.get(list_key, [])}
    a = {e[id_key]: e for e in after.get(list_key, [])}
    name = lambda e: (e.get(label) or "")[:60]
    added = [name(a[k]) for k in a.keys() - b.keys()]
    removed = [name(b[k]) for k in b.keys() - a.keys()]
    edited = [name(a[k]) for k in a.keys() & b.keys() if a[k] != b[k]]
    return {"added": added, "removed": removed, "edited": edited, "text": ""}


# --- Flagged AI questions -> reviewer KB ----------------------------------------

def flag_note_text(flag):
    text = f"Pertanyaan AI yang ditandai kurang pas: “{flag.question}”. Alasan: {', '.join(flag.reason_labels)}."
    if flag.comment:
        text += f" Komentar: {flag.comment}"
    return text


def record_flag(flag):
    """Add the flag as a note in the deck reviewer's KB (new version)."""
    kb = reviewer_kb(flag.deck.reviewer, create=True)
    if kb.version_number == 0:
        create_version(kb, {"items": []}, source=Source.SEED, change_note="KB reviewer dibuat")
    key = f"flag-{flag.pk}"
    item = {"key": key, "origin": "flag", "feedback_id": None, "text": flag_note_text(flag)[:4000],
            "presented_on": "", "session_type": "", "deck_title": flag.deck.title}
    version = upsert_entry(kb, item, expected_number=None,
                           note=f"Menandai pertanyaan #{flag.finding_index} di “{flag.deck.title}”")
    flag.kb_key = key
    flag.kb_version = version.number
    flag.save(update_fields=["kb_key", "kb_version"])
    return kb, version


def withdraw_flag(flag):
    """Remove the flag's note from the reviewer KB (new version), if it is still there."""
    kb = reviewer_kb(flag.deck.reviewer)
    if kb and flag.kb_key and get_entry(kb, flag.kb_key):
        return remove_entry(kb, flag.kb_key, expected_number=None,
                            note=f"Membatalkan tanda pertanyaan #{flag.finding_index} di “{flag.deck.title}”")
    return None
