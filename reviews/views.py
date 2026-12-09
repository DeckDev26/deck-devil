"""Views for Upload, History, the detail drawer, feedback and retry.

Template names and context keys are the UI contract documented in
handbook/UI_INTEGRATION.md. Change them only together with that file."""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .forms import DeckUploadForm, FeedbackForm
from .models import Deck, Reviewer, ReviewerFeedback
from .runner import claim_for_retry, run_review


def workspace_key_for(request):
    """Single fake workspace. Never read from POST/GET (CONTRACTS.md)."""
    return settings.DEMO_WORKSPACE_KEY


def _scoped_deck(request, deck_id):
    return get_object_or_404(
        Deck.objects.select_related("reviewer"),
        pk=deck_id,
        workspace_key=workspace_key_for(request),
    )


def _history_url(deck_id=None):
    url = reverse("reviews:history")
    return f"{url}?open={deck_id}" if deck_id else url


def _drawer_context(deck, feedback_form=None):
    return {
        "deck": deck,
        "feedback_list": deck.feedback.all(),
        "feedback_form": feedback_form or FeedbackForm(),
    }


def _upload_context(request, form):
    return {
        "form": form,
        "reviewers": Reviewer.objects.filter(workspace_key=workspace_key_for(request)),
        "max_upload_mb": settings.DECK_MAX_UPLOAD_BYTES // (1024 * 1024),
        "active_nav": "upload",
    }


@require_GET
def upload(request):
    form = DeckUploadForm(workspace_key=workspace_key_for(request))
    return render(request, "reviews/upload.html", _upload_context(request, form))


@require_POST
def deck_create(request):
    workspace_key = workspace_key_for(request)
    form = DeckUploadForm(request.POST, request.FILES, workspace_key=workspace_key)
    if not form.is_valid():
        return render(request, "reviews/upload.html", _upload_context(request, form), status=400)

    upload_file = form.cleaned_data["deck_file"]
    title = upload_file.name.rsplit(".", 1)[0][:255] or "Untitled deck"
    deck = Deck.objects.create(
        workspace_key=workspace_key,
        title=title,
        private_file=upload_file,
        business_question=form.cleaned_data["business_question"],
        reviewer=form.resolve_reviewer(),
        status=Deck.Status.PROCESSING,
    )
    run_review(deck)
    return redirect(_history_url(deck.pk))


@require_GET
def history(request):
    workspace_key = workspace_key_for(request)
    decks = Deck.objects.filter(workspace_key=workspace_key).select_related("reviewer")
    open_deck = None
    open_id = request.GET.get("open", "")
    if open_id.isdigit():
        open_deck = decks.filter(pk=int(open_id)).first()
    context = {"decks": decks, "open_deck": open_deck, "active_nav": "history"}
    if open_deck:
        context.update(_drawer_context(open_deck))
    return render(request, "reviews/history.html", context)


@require_GET
def deck_detail(request, deck_id):
    """Drawer body as an HTML fragment (fetched by static/reviews/app.js)."""
    deck = _scoped_deck(request, deck_id)
    return render(request, "reviews/partials/deck_drawer.html", _drawer_context(deck))


@require_POST
def deck_feedback(request, deck_id):
    deck = _scoped_deck(request, deck_id)
    form = FeedbackForm(request.POST)
    if not form.is_valid():
        decks = Deck.objects.filter(workspace_key=deck.workspace_key).select_related("reviewer")
        context = {"decks": decks, "open_deck": deck, "active_nav": "history"}
        context.update(_drawer_context(deck, feedback_form=form))
        return render(request, "reviews/history.html", context, status=400)

    ReviewerFeedback.objects.create(deck=deck, note=form.cleaned_data["note"])
    messages.success(request, "Feedback tersimpan.")
    return redirect(_history_url(deck.pk))


@require_POST
def deck_retry(request, deck_id):
    deck = _scoped_deck(request, deck_id)
    if claim_for_retry(deck.pk, deck.workspace_key):
        deck.refresh_from_db()
        run_review(deck)
    else:
        messages.info(request, "Deck ini tidak sedang gagal, jadi tidak di-retry.")
    return redirect(_history_url(deck.pk))
