from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import stub_data
from .forms import FeedbackForm, UploadForm


def _ctx(active, **extra):
    return {"active": active, "mock_label": stub_data.MOCK_LABEL, **extra}


def _deck_or_404(deck_id):
    deck = stub_data.get_deck(deck_id)
    if deck is None:
        raise Http404("Deck not found")
    return deck


@require_GET
def upload(request):
    return render(request, "reviews/upload.html", _ctx(
        "home", form=UploadForm(), decks=stub_data.DECKS[:3], reviewers=stub_data.REVIEWERS))


@require_POST
def create_deck(request):
    form = UploadForm(request.POST, request.FILES)
    if not form.is_valid():
        # Keep the other fields on error (DESIGN.md) by re-rendering the bound form.
        return render(request, "reviews/upload.html", _ctx(
            "home", form=form, decks=stub_data.DECKS[:3], reviewers=stub_data.REVIEWERS), status=400)
    # TODO(Faris/Charles): persist Deck + call review_deck() once models/service exist.
    messages.info(request, "Upload accepted. Real processing is not wired yet; showing mock results.")
    return redirect("reviews:history")


@require_GET
def history(request):
    decks = stub_data.DECKS
    return render(request, "reviews/history.html", _ctx(
        "history", decks=decks,
        stats={"decks": len(decks), "presentations": sum(d["records"] for d in decks),
               "reviewers": len(stub_data.REVIEWERS)}))


@require_GET
def deck_detail(request, deck_id):
    deck = _deck_or_404(deck_id)
    tab = request.GET.get("tab", "records")
    if tab not in {"records", "questions", "file"}:
        tab = "records"
    return render(request, "reviews/detail.html", _ctx(
        "history", deck=deck, tab=tab, records=stub_data.RECORDS if deck["id"] == 1 else [],
        questions=stub_data.QUESTIONS, reviewers=stub_data.REVIEWERS, form=FeedbackForm()))


@require_GET
def deck_questions(request, deck_id):
    deck = _deck_or_404(deck_id)
    return render(request, "reviews/questions.html", _ctx(
        "history", deck=deck, questions=stub_data.QUESTIONS))


@require_POST
def save_feedback(request, deck_id):
    deck = _deck_or_404(deck_id)
    form = FeedbackForm(request.POST)
    if not form.is_valid():
        return render(request, "reviews/detail.html", _ctx(
            "history", deck=deck, tab="records", records=stub_data.RECORDS if deck["id"] == 1 else [],
            questions=stub_data.QUESTIONS, reviewers=stub_data.REVIEWERS, form=form), status=400)
    # TODO(Faris/Charles): persist ReviewerFeedback scoped by workspace.
    messages.info(request, "Feedback validated. Persistence is not wired yet (mock mode).")
    return redirect("reviews:detail", deck_id=deck["id"])


@require_POST
def retry_deck(request, deck_id):
    deck = _deck_or_404(deck_id)
    messages.info(request, "Retry requested (mock mode, no new deck is created).")
    return redirect("reviews:detail", deck_id=deck["id"])


@require_GET
def reviewers(request):
    return render(request, "reviews/reviewers.html", _ctx("reviewers", reviewers=stub_data.REVIEWERS))


@require_GET
def kb(request):
    return render(request, "reviews/kb.html", _ctx(
        "kb", guides=stub_data.GUIDES, checklist=stub_data.CHECKLIST))
