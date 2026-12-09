"""Views. Template names and context keys are the UI contract documented in
handbook/UI_INTEGRATION.md. Change them only together with that file."""
import re
import uuid

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import kb as kb_ops
from .forms import (
    ArchiveForm, DeckUploadForm, DocEditForm, DocFormSet, KBEditMetaForm, NoteEditForm,
    PresentationRecordForm, QuestionFlagForm,
    ReviewerForm, ReviewerItemFormSet, ToplineCSVForm,
)
from .kb_loader import DEFAULT_SOURCES
from .models import Deck, KnowledgeBase, QuestionFlag, Reviewer, ReviewerFeedback
from .runner import claim_for_retry, run_review

DECK_TABS = ("questions", "records", "file")


def workspace_key_for(request):
    """Single fake workspace. Never read from POST/GET (CONTRACTS.md)."""
    return settings.DEMO_WORKSPACE_KEY


def _deck_url(deck_id, tab="questions"):
    return f"{reverse('reviews:deck_detail', args=[deck_id])}?tab={tab}"


def _scoped_deck(request, deck_id):
    return get_object_or_404(
        Deck.objects.select_related("reviewer"), pk=deck_id,
        workspace_key=workspace_key_for(request),
    )


def _scoped_kb(request, kb_id):
    return get_object_or_404(
        KnowledgeBase.objects.select_related("current_version", "reviewer"), pk=kb_id,
        workspace_key=workspace_key_for(request),
    )


def _reviewers(workspace_key):
    return Reviewer.objects.filter(workspace_key=workspace_key)


# --- Home / upload ------------------------------------------------------------

def _home_context(request, form):
    workspace_key = workspace_key_for(request)
    recent = (Deck.objects.filter(workspace_key=workspace_key)
              .annotate(record_count=Count("feedback"))
              .order_by("-uploaded_at", "-id")[:3])  # GROUP BY drops Meta.ordering
    return {
        "form": form,
        "reviewers": _reviewers(workspace_key),
        "recent_decks": recent,
        "today": timezone.localdate(),
        # Rough duration for the progress bar: a live AI call takes far longer than the fixture.
        "review_eta_seconds": 40 if settings.DECK_REVIEW_MODE == "live" else 10,
        "max_upload_mb": settings.DECK_MAX_UPLOAD_BYTES // (1024 * 1024),
        "active_nav": "home",
    }


@require_GET
def home(request):
    form = DeckUploadForm(workspace_key=workspace_key_for(request))
    return render(request, "reviews/home.html", _home_context(request, form))


@require_POST
def deck_create(request):
    workspace_key = workspace_key_for(request)
    form = DeckUploadForm(request.POST, request.FILES, workspace_key=workspace_key)
    if not form.is_valid():
        return render(request, "reviews/home.html", _home_context(request, form), status=400)

    upload = form.cleaned_data["deck_file"]
    deck = Deck.objects.create(
        workspace_key=workspace_key,
        title=form.deck_title(),
        original_filename=upload.name[:255],
        slide_count=form.slide_count,
        category=form.cleaned_data.get("category", "").strip(),
        private_file=upload,
        business_question=form.cleaned_data["business_question"],
        reviewer=form.resolve_reviewer(),
        status=Deck.Status.PROCESSING,
    )
    run_review(deck)
    return redirect(_deck_url(deck.pk, "questions"))


# --- Deck files ---------------------------------------------------------------

@require_GET
def history(request):
    workspace_key = workspace_key_for(request)
    decks = (Deck.objects.filter(workspace_key=workspace_key)
             .select_related("reviewer").annotate(record_count=Count("feedback")))
    q = request.GET.get("q", "").strip()
    if q:
        decks = decks.filter(Q(title__icontains=q) | Q(original_filename__icontains=q))
    sort = request.GET.get("sort", "newest")
    decks = decks.order_by({"oldest": "uploaded_at", "title": "title"}.get(sort, "-uploaded_at"), "-id")
    return render(request, "reviews/history.html", {
        "decks": decks,
        "q": q,
        "sort": sort,
        "deck_count": Deck.objects.filter(workspace_key=workspace_key).count(),
        "presentation_count": ReviewerFeedback.objects.filter(deck__workspace_key=workspace_key).count(),
        "reviewer_count": _reviewers(workspace_key).count(),
        "active_nav": "decks",
    })


def _deck_detail_context(request, deck, record_form=None, tab="questions"):
    flags = {f.finding_index: f for f in deck.flags.all()}
    reviewer_kb = kb_ops.reviewer_kb(deck.reviewer)
    questions = [{"n": i, "f": f, "flag": flags.get(i)} for i, f in enumerate(deck.findings, start=1)]
    return {
        "deck": deck,
        "questions": questions,
        "flag_count": len(flags),
        "flags": sorted(flags.values(), key=lambda f: f.finding_index),
        "reviewer_kb": reviewer_kb,
        "flag_reasons": QuestionFlag.Reason.choices,
        "tab": tab,
        "records": deck.feedback.select_related("reviewer"),
        "record_form": record_form or PresentationRecordForm(workspace_key=deck.workspace_key),
        "reviewers": _reviewers(deck.workspace_key),
        "active_nav": "decks",
    }


@require_GET
def deck_detail(request, deck_id):
    deck = _scoped_deck(request, deck_id)
    tab = request.GET.get("tab", "questions")
    if tab not in DECK_TABS:
        tab = "questions"
    return render(request, "reviews/deck_detail.html", _deck_detail_context(request, deck, tab=tab))


@require_POST
def deck_feedback(request, deck_id):
    deck = _scoped_deck(request, deck_id)
    form = PresentationRecordForm(request.POST, workspace_key=deck.workspace_key)
    if not form.is_valid():
        context = _deck_detail_context(request, deck, record_form=form, tab="records")
        return render(request, "reviews/deck_detail.html", context, status=400)

    with transaction.atomic():
        record = ReviewerFeedback.objects.create(
            deck=deck, reviewer=form.resolve_reviewer(),
            presented_on=form.cleaned_data["presented_on"],
            session_type=form.cleaned_data["session_type"],
            note=form.cleaned_data["note"],
        )
        version = kb_ops.sync_feedback(record, created=True)
    messages.success(request, f"Tersimpan. KB {record.reviewer.name} ikut belajar (sekarang v{version.number}).")
    return redirect(_deck_url(deck.pk, "records"))


@require_http_methods(["GET", "POST"])
def feedback_edit(request, feedback_id):
    record = get_object_or_404(
        ReviewerFeedback.objects.select_related("deck", "reviewer"), pk=feedback_id,
        deck__workspace_key=workspace_key_for(request),
    )
    form = PresentationRecordForm.for_record(record, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        previous_reviewer_id = record.reviewer_id
        with transaction.atomic():
            record.reviewer = form.resolve_reviewer()
            record.presented_on = form.cleaned_data["presented_on"]
            record.session_type = form.cleaned_data["session_type"]
            record.note = form.cleaned_data["note"]
            record.save()
            kb_ops.sync_feedback(record, created=False, previous_reviewer_id=previous_reviewer_id)
        messages.success(request, "Record diperbarui. KB reviewer menyimpannya sebagai versi baru.")
        return redirect(_deck_url(record.deck_id, "records"))
    status = 400 if request.method == "POST" else 200
    return render(request, "reviews/feedback_edit.html", {
        "record": record, "form": form, "reviewers": _reviewers(record.deck.workspace_key),
        "active_nav": "decks",
    }, status=status)


@require_GET
def deck_slide(request, deck_id, n):
    """Private slide picture, only inside the deck's workspace."""
    from django.http import FileResponse

    from .slide_render import slide_path

    deck = _scoped_deck(request, deck_id)
    path = slide_path(deck, n)
    if not 1 <= n <= deck.slide_previews or not path.exists():
        raise Http404("Gambar slide tidak tersedia.")
    response = FileResponse(path.open("rb"), content_type="image/png")
    response["Cache-Control"] = "private, max-age=3600"
    return response


def _question_url(deck_id, n):
    return f"{reverse('reviews:deck_detail', args=[deck_id])}?tab=questions#q-{n}"


@require_POST
def question_flag(request, deck_id, n):
    deck = _scoped_deck(request, deck_id)
    if not 1 <= n <= len(deck.findings):
        raise Http404("Pertanyaan tidak ditemukan.")
    form = QuestionFlagForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Pilih minimal satu alasan kenapa pertanyaan ini kurang pas.")
        return redirect(_question_url(deck.pk, n))
    if deck.flags.filter(finding_index=n).exists():
        messages.info(request, "Pertanyaan ini sudah ditandai.")
        return redirect(_question_url(deck.pk, n))
    with transaction.atomic():
        finding = deck.findings[n - 1]
        flag = QuestionFlag.objects.create(
            deck=deck, finding_index=n, question=finding.get("question", "")[:2000],
            reasons=form.cleaned_data["reasons"], comment=form.cleaned_data["comment"].strip(),
        )
        kb, version = kb_ops.record_flag(flag)
    messages.success(request, f"Terima kasih! Pertanyaan #{n} ditandai dan tercatat di {kb.name} sebagai v{version.number}. "
                              "Lihat di tab Presentation records atau di menu KB.")
    return redirect(_question_url(deck.pk, n))


@require_POST
def question_unflag(request, deck_id, n):
    deck = _scoped_deck(request, deck_id)
    flag = get_object_or_404(QuestionFlag, deck=deck, finding_index=n)
    with transaction.atomic():
        kb_ops.withdraw_flag(flag)
        flag.delete()
    messages.info(request, "Tanda dibatalkan. Catatannya juga dicabut dari KB reviewer (versi lama tetap tersimpan).")
    return redirect(_question_url(deck.pk, n))


@require_POST
def deck_retry(request, deck_id):
    deck = _scoped_deck(request, deck_id)
    if claim_for_retry(deck.pk, deck.workspace_key):
        deck.refresh_from_db()
        run_review(deck)
    else:
        messages.info(request, "Deck ini tidak sedang gagal, jadi tidak di-retry.")
    return redirect(_deck_url(deck.pk, "questions"))


# --- Reviewers ----------------------------------------------------------------

@require_GET
def reviewers(request):
    workspace_key = workspace_key_for(request)
    rows = _reviewers(workspace_key).annotate(
        record_count=Count("feedback", distinct=True),
        decks_reviewed=Count("feedback__deck", distinct=True),
        last_feedback_at=Max("feedback__presented_on"),
    )
    q = request.GET.get("q", "").strip()
    if q:
        rows = rows.filter(Q(name__icontains=q) | Q(role__icontains=q))
    sort = request.GET.get("sort", "recent")
    rows = rows.order_by("name") if sort == "name" else rows.order_by("-last_feedback_at", "name")
    rows = list(rows)
    latest = {}
    for record in (ReviewerFeedback.objects.filter(reviewer__in=rows)
                   .select_related("deck").order_by("reviewer_id", "-presented_on", "-created_at")):
        latest.setdefault(record.reviewer_id, record)
    for reviewer in rows:
        reviewer.latest_feedback = latest.get(reviewer.pk)
    return render(request, "reviews/reviewers.html", {
        "reviewers": rows, "q": q, "sort": sort, "active_nav": "reviewers",
    })


@require_http_methods(["GET", "POST"])
def reviewer_detail(request, reviewer_id):
    reviewer = get_object_or_404(Reviewer, pk=reviewer_id, workspace_key=workspace_key_for(request))
    form = ReviewerForm(request.POST or None, reviewer=reviewer)
    if request.method == "POST" and form.is_valid():
        reviewer.name = form.cleaned_data["name"]
        reviewer.role = form.cleaned_data["role"].strip()
        reviewer.save()
        messages.success(request, "Reviewer diperbarui.")
        return redirect("reviews:reviewer_detail", reviewer_id=reviewer.pk)
    return render(request, "reviews/reviewer_detail.html", {
        "reviewer": reviewer,
        "form": form,
        "records": reviewer.feedback.select_related("deck"),
        "kb": kb_ops.reviewer_kb(reviewer),
        "active_nav": "reviewers",
    }, status=400 if request.method == "POST" else 200)


# --- Knowledge bases ----------------------------------------------------------

KB_DESCRIPTIONS = {
    "macro": "Kondisi ekonomi Indonesia: pertumbuhan, inflasi, suku bunga, dan kalender belanja. "
             "AI memakainya saat deck menyalahkan “daya beli” atau musim.",
    "shopee": "Biaya, program, logistik, dan aturan seller Shopee dari sumber publik. "
              "AI memakainya saat deck membahas biaya atau program seller.",
    "content": "Cara kerja Live, Video, kreator, dan MCN, plus arti metriknya. "
               "AI memakainya untuk pertanyaan soal pertumbuhan konten.",
    "competitor": "Biaya dan program TikTok Shop sebagai pembanding. "
                  "AI memakainya saat deck menyebut kompetitor.",
    "topline": "Angka acuan ADO dan ADG per bulan. Dipakai untuk mencocokkan angka di slide.",
    "reviewer": "Apa yang biasanya ditanyakan reviewer ini, dari catatan rapat dan pertanyaan yang ditandai.",
}


def _kb_background(kind):
    """Static URL of the card illustration (a photo .jpg wins over the .svg), else ''."""
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    for ext in ("jpg", "svg"):
        name = f"reviews/img/kb/{kind}.{ext}"
        if finders.find(name):
            return static(name)
    return ""


@require_GET
def kb_list(request):
    workspace_key = workspace_key_for(request)
    kb_ops.ensure_default_kbs(workspace_key)
    show_archived = request.GET.get("archived") == "1"
    all_kbs = KnowledgeBase.objects.filter(workspace_key=workspace_key).select_related(
        "current_version", "reviewer")
    reviewer_kbs = all_kbs.filter(kind=KnowledgeBase.Kind.REVIEWER, is_archived=show_archived)
    default_kbs = sorted(
        all_kbs.filter(kind__in=KnowledgeBase.DEFAULT_KINDS),
        key=lambda k: KnowledgeBase.DEFAULT_KINDS.index(k.kind))
    reviewer_kbs = list(reviewer_kbs.order_by("name"))
    for kb in default_kbs + reviewer_kbs:
        kb.description = KB_DESCRIPTIONS.get(kb.kind, "")
        kb.background = _kb_background(kb.kind)
    return render(request, "reviews/kb_list.html", {
        "default_kbs": default_kbs,
        "reviewer_kbs": reviewer_kbs,
        "show_archived": show_archived,
        "archived_count": all_kbs.filter(is_archived=True).count(),
        "active_nav": "kb",
    })


def _versions_with_changes(kb):
    versions = list(kb.versions.order_by("number"))
    previous = {}
    for v in versions:
        v.changes = kb_ops.change_summary(previous, v.content)
        previous = v.content
    return list(reversed(versions))


def _offer_undo(request, kb, version):
    """One-shot toast: undo = restore the version before this change."""
    if version.number > 1:
        request.session["kb_undo"] = {
            "kb_id": kb.pk, "restore_to": version.number - 1, "expected": version.number,
            "label": f"{kb.name} disimpan sebagai v{version.number}",
        }


@require_GET
def kb_detail(request, kb_id):
    kb = _scoped_kb(request, kb_id)
    return render(request, "reviews/kb_detail.html", {
        "kb": kb, "content": kb.content, "versions": _versions_with_changes(kb), "active_nav": "kb",
    })


@require_http_methods(["GET", "POST"])
def kb_entry_edit(request, kb_id, entry_id=None):
    """Edit (or, with entry_id None, add) one document or one reviewer note."""
    kb = _scoped_kb(request, kb_id)
    if kb.kind == KnowledgeBase.Kind.TOPLINE:
        return redirect("reviews:kb_edit", kb_id=kb.pk)
    if kb.is_archived:
        messages.error(request, "KB ini diarsipkan. Pulihkan dulu sebelum mengedit.")
        return redirect("reviews:kb_detail", kb_id=kb.pk)
    entry = kb_ops.get_entry(kb, entry_id) if entry_id else None
    if entry_id and entry is None:
        raise Http404("Konten tidak ditemukan di versi aktif.")
    form_class = DocEditForm if kb.is_public else NoteEditForm
    initial = {"expected_version": kb.version_number, **(entry or {})}
    form = form_class(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = {k: v for k, v in form.cleaned_data.items() if k != "expected_version"}
        if kb.is_public:
            prefix = DEFAULT_SOURCES.get(kb.kind, kb.kind).split("/")[0]
            slug = re.sub(r"[^a-z0-9]+", "-", data["title"].lower()).strip("-")[:60] or "doc"
            data["doc_id"] = entry["doc_id"] if entry else f"{prefix}/manual-{slug}-{uuid.uuid4().hex[:6]}"
            label = data["title"]
        else:
            data.update(entry or {"key": f"manual-{uuid.uuid4().hex[:12]}", "origin": "manual",
                                  "feedback_id": None, "presented_on": "", "session_type": "",
                                  "deck_title": ""})
            data["text"] = form.cleaned_data["text"]
            label = data["text"][:40]
        verb = "Mengubah" if entry else "Menambah"
        try:
            version = kb_ops.upsert_entry(kb, data, expected_number=form.cleaned_data["expected_version"],
                                          note=f"{verb} “{label}”")
        except kb_ops.StaleVersionError as exc:
            messages.error(request, str(exc))
            return redirect("reviews:kb_detail", kb_id=kb.pk)
        except kb_ops.KBError as exc:
            form.add_error(None, str(exc))
        else:
            _offer_undo(request, kb, version)
            return redirect(f"{reverse('reviews:kb_detail', args=[kb.pk])}#entry-{data.get('doc_id') or data.get('key')}")
    return render(request, "reviews/kb_entry_edit.html", {
        "kb": kb, "entry": entry, "form": form, "active_nav": "kb",
    }, status=400 if request.method == "POST" else 200)


def kb_entry_new(request, kb_id):
    return kb_entry_edit(request, kb_id, entry_id=None)


@require_POST
def kb_entry_remove(request, kb_id, entry_id):
    kb = _scoped_kb(request, kb_id)
    entry = kb_ops.get_entry(kb, entry_id)
    if entry is None or kb.is_archived or kb.kind == KnowledgeBase.Kind.TOPLINE:
        raise Http404("Konten tidak ditemukan.")
    try:
        expected = int(request.POST.get("expected_version", ""))
    except ValueError:
        expected = None
    label = (entry.get("title") or entry.get("text") or "")[:40]
    try:
        version = kb_ops.remove_entry(kb, entry_id, expected_number=expected, note=f"Menghapus “{label}”")
    except kb_ops.KBError as exc:
        messages.error(request, str(exc))
    else:
        _offer_undo(request, kb, version)
    return redirect("reviews:kb_detail", kb_id=kb.pk)


def _kb_edit_forms(kb, data=None):
    content = kb.content
    if kb.is_public:
        return DocFormSet(data, initial=content.get("docs", []), prefix="docs")
    if kb.kind == KnowledgeBase.Kind.TOPLINE:
        return ToplineCSVForm(data, initial={
            "csv_text": kb_ops.topline_rows_to_csv_text(content.get("rows", []))})
    return ReviewerItemFormSet(data, initial=content.get("items", []), prefix="items")


def _content_from_forms(kb, forms_):
    if kb.is_public:
        prefix = DEFAULT_SOURCES.get(kb.kind, kb.kind).split("/")[0]
        return {"docs": [f.doc(prefix) for f in forms_.forms
                         if f.cleaned_data and not f.cleaned_data.get("DELETE")]}
    if kb.kind == KnowledgeBase.Kind.TOPLINE:
        return {"rows": kb_ops.parse_topline_csv_text(forms_.cleaned_data["csv_text"])}
    return {"items": [f.item() for f in forms_.forms
                      if f.cleaned_data and not f.cleaned_data.get("DELETE")]}


@require_http_methods(["GET", "POST"])
def kb_edit(request, kb_id):
    kb = _scoped_kb(request, kb_id)
    if kb.is_archived:
        messages.error(request, "KB ini diarsipkan. Pulihkan dulu sebelum mengedit.")
        return redirect("reviews:kb_detail", kb_id=kb.pk)
    if kb.kind != KnowledgeBase.Kind.TOPLINE and request.method == "GET":
        # Documents and notes are edited one at a time from the KB page.
        return redirect("reviews:kb_detail", kb_id=kb.pk)
    if request.method == "POST":
        meta = KBEditMetaForm(request.POST)
        body = _kb_edit_forms(kb, request.POST)
        if meta.is_valid() and body.is_valid():
            try:
                kb_ops.create_version(
                    kb, _content_from_forms(kb, body),
                    source=kb_ops.Source.MANUAL_EDIT,
                    change_note=meta.cleaned_data["change_note"] or "Update manual",
                    expected_number=meta.cleaned_data["expected_version"],
                )
            except kb_ops.StaleVersionError as exc:
                messages.error(request, str(exc))
                return redirect("reviews:kb_detail", kb_id=kb.pk)
            except kb_ops.KBError as exc:
                meta.add_error(None, str(exc))
            else:
                _offer_undo(request, kb, kb.current_version)
                return redirect("reviews:kb_detail", kb_id=kb.pk)
        status = 400
    else:
        meta = KBEditMetaForm(initial={"expected_version": kb.version_number})
        body = _kb_edit_forms(kb)
        status = 200
    return render(request, "reviews/kb_edit.html", {
        "kb": kb, "meta_form": meta, "body_form": body, "active_nav": "kb",
    }, status=status)


@require_GET
def kb_version(request, kb_id, number):
    kb = _scoped_kb(request, kb_id)
    version = kb.versions.filter(number=number).first()
    if version is None:
        raise Http404("Versi tidak ditemukan.")
    return render(request, "reviews/kb_version.html", {
        "kb": kb, "version": version, "content": version.content,
        "is_current": version.number == kb.version_number, "active_nav": "kb",
    })


@require_POST
def kb_restore(request, kb_id, number):
    kb = _scoped_kb(request, kb_id)
    if kb.is_archived:
        messages.error(request, "KB ini diarsipkan. Pulihkan dulu sebelum restore versi.")
        return redirect("reviews:kb_detail", kb_id=kb.pk)
    try:
        expected = int(request.POST.get("expected_version", ""))
    except ValueError:
        expected = None
    try:
        version = kb_ops.restore_version(kb, number, expected_number=expected)
    except kb_ops.KBError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Kembali ke isi v{number} (disimpan sebagai v{version.number}). Tidak ada yang hilang.")
    return redirect("reviews:kb_detail", kb_id=kb.pk)


@require_http_methods(["GET", "POST"])
def kb_archive(request, kb_id):
    kb = _scoped_kb(request, kb_id)
    if not kb.can_archive:
        messages.error(request, "KB default tidak bisa diarsipkan." if kb.is_default
                       else "KB ini sudah diarsipkan.")
        return redirect("reviews:kb_detail", kb_id=kb.pk)
    form = ArchiveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            kb_ops.archive(kb, typed_name=form.cleaned_data["typed_name"],
                           reason=form.cleaned_data["reason"])
        except kb_ops.KBError as exc:
            form.add_error(None, str(exc))
        else:
            messages.success(request, f"{kb.name} diarsipkan. Semua versinya tetap tersimpan.")
            return redirect("reviews:kb_list")
    return render(request, "reviews/kb_archive.html", {
        "kb": kb, "form": form, "active_nav": "kb",
    }, status=400 if request.method == "POST" else 200)


@require_POST
def kb_unarchive(request, kb_id):
    kb = _scoped_kb(request, kb_id)
    kb_ops.unarchive(kb)
    messages.success(request, f"{kb.name} aktif lagi.")
    return redirect("reviews:kb_detail", kb_id=kb.pk)


# --- Help ---------------------------------------------------------------------

@require_GET
def help_page(request):
    return render(request, "reviews/help.html", {"active_nav": "help"})
