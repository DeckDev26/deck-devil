"""Request-level tests: scope, upload validation, feedback, retry (TESTS.md)."""
from types import SimpleNamespace
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from reviews import errors
from reviews.models import Deck, Reviewer, ReviewerFeedback
from reviews.runner import reviewer_notes_for

from .helpers import TempUploadsMixin, pptx_upload


def make_deck(reviewer, workspace_key="demo", status=Deck.Status.READY, **kwargs):
    return Deck.objects.create(
        workspace_key=workspace_key, title="Live subsidy", private_file=pptx_upload(),
        business_question="Should we scale the Live campaign?", reviewer=reviewer,
        status=status, **kwargs,
    )


class UploadTests(TempUploadsMixin, TestCase):
    def post_deck(self, **overrides):
        data = {
            "deck_file": pptx_upload(),
            "business_question": "Should we scale the Live campaign?",
            "new_reviewer_name": "Reviewer A",
        }
        data.update(overrides)
        return self.client.post(reverse("reviews:deck_create"), data)

    def test_upload_page_renders(self):
        res = self.client.get(reverse("reviews:upload"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'name="deck_file"')

    def test_valid_upload_creates_ready_demo_deck_and_opens_drawer(self):
        res = self.post_deck()
        deck = Deck.objects.get()
        self.assertRedirects(res, f"{reverse('reviews:history')}?open={deck.pk}")
        self.assertEqual(deck.status, Deck.Status.READY)
        self.assertTrue(deck.is_demo)
        self.assertEqual(deck.workspace_key, "demo")
        self.assertIsNotNone(deck.reviewed_at)
        page = self.client.get(res.url)
        self.assertContains(page, "Demo fixture")
        self.assertContains(page, 'id="deck-drawer"')

    def test_new_reviewer_name_reuses_existing(self):
        existing = Reviewer.objects.create(workspace_key="demo", name="Reviewer A")
        self.post_deck(new_reviewer_name="reviewer a")
        self.assertEqual(Reviewer.objects.count(), 1)
        self.assertEqual(Deck.objects.get().reviewer, existing)

    def test_rejects_non_pptx_archive(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        bad = SimpleUploadedFile("deck.pptx", b"not a zip")
        res = self.post_deck(deck_file=bad)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Deck.objects.exists())
        # Other fields are kept on error.
        self.assertContains(res, "Should we scale the Live campaign?", status_code=400)

    def test_rejects_macro_and_pptm(self):
        self.assertEqual(self.post_deck(deck_file=pptx_upload(macro=True)).status_code, 400)
        self.assertEqual(self.post_deck(deck_file=pptx_upload(name="d.pptm")).status_code, 400)
        self.assertFalse(Deck.objects.exists())

    @override_settings(DECK_MAX_SLIDES=2)
    def test_rejects_too_many_slides(self):
        self.assertEqual(self.post_deck(deck_file=pptx_upload(slides=3)).status_code, 400)

    def test_requires_reviewer(self):
        res = self.post_deck(new_reviewer_name="")
        self.assertEqual(res.status_code, 400)

    def test_reviewer_from_other_workspace_is_rejected(self):
        other = Reviewer.objects.create(workspace_key="other", name="Outsider")
        res = self.post_deck(new_reviewer_name="", reviewer=str(other.pk))
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Deck.objects.exists())


class ScopeTests(TempUploadsMixin, TestCase):
    def test_deck_from_other_workspace_is_404(self):
        outsider = Reviewer.objects.create(workspace_key="other", name="X")
        deck = make_deck(outsider, workspace_key="other")
        for name in ("deck_detail",):
            self.assertEqual(self.client.get(reverse(f"reviews:{name}", args=[deck.pk])).status_code, 404)
        for name in ("deck_feedback", "deck_retry"):
            res = self.client.post(reverse(f"reviews:{name}", args=[deck.pk]), {"note": "x"})
            self.assertEqual(res.status_code, 404)
        self.assertFalse(ReviewerFeedback.objects.exists())

    def test_history_only_lists_own_workspace(self):
        make_deck(Reviewer.objects.create(workspace_key="demo", name="A"))
        hidden = make_deck(Reviewer.objects.create(workspace_key="other", name="B"), workspace_key="other")
        hidden.title = "Secret other deck"
        hidden.save()
        res = self.client.get(reverse("reviews:history"))
        self.assertNotContains(res, "Secret other deck")

    def test_empty_history_message(self):
        self.assertContains(self.client.get(reverse("reviews:history")), "Belum ada deck")


class FeedbackTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.a = Reviewer.objects.create(workspace_key="demo", name="Reviewer A")
        self.b = Reviewer.objects.create(workspace_key="demo", name="Reviewer B")

    def test_save_feedback_persists_separately_from_ai_result(self):
        deck = make_deck(self.a, result={"findings": []})
        res = self.client.post(reverse("reviews:deck_feedback", args=[deck.pk]),
                               {"note": "Ask whether Live gained at Video's expense"})
        self.assertRedirects(res, f"{reverse('reviews:history')}?open={deck.pk}")
        fb = ReviewerFeedback.objects.get()
        self.assertEqual(fb.reviewer, self.a)
        deck.refresh_from_db()
        self.assertEqual(deck.result, {"findings": []})  # AI result untouched

    def test_empty_feedback_is_rejected(self):
        deck = make_deck(self.a)
        res = self.client.post(reverse("reviews:deck_feedback", args=[deck.pk]), {"note": "  "})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(ReviewerFeedback.objects.exists())

    def test_notes_reach_same_reviewer_only(self):
        first_a = make_deck(self.a)
        ReviewerFeedback.objects.create(deck=first_a, note="Ask whether Live gained at Video's expense")
        new_a, new_b = make_deck(self.a), make_deck(self.b)
        self.assertEqual([n["note"] for n in reviewer_notes_for(new_a)],
                         ["Ask whether Live gained at Video's expense"])
        self.assertEqual(reviewer_notes_for(new_b), [])


class RetryTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.a = Reviewer.objects.create(workspace_key="demo", name="A")

    def test_retry_failed_deck_updates_same_row(self):
        deck = make_deck(self.a, status=Deck.Status.FAILED, error_code=errors.PROVIDER_FAILED)
        res = self.client.post(reverse("reviews:deck_retry", args=[deck.pk]))
        self.assertRedirects(res, f"{reverse('reviews:history')}?open={deck.pk}")
        self.assertEqual(Deck.objects.count(), 1)
        deck.refresh_from_db()
        self.assertEqual(deck.status, Deck.Status.READY)
        self.assertIsNone(deck.error_code)

    def test_retry_ignored_when_not_failed(self):
        deck = make_deck(self.a, status=Deck.Status.PROCESSING)
        self.client.post(reverse("reviews:deck_retry", args=[deck.pk]))
        deck.refresh_from_db()
        self.assertEqual(deck.status, Deck.Status.PROCESSING)
        self.assertEqual(Deck.objects.count(), 1)


@override_settings(DECK_REVIEW_MODE="service")
class ServiceModeTests(TempUploadsMixin, TestCase):
    def upload(self):
        return self.client.post(reverse("reviews:deck_create"), {
            "deck_file": pptx_upload(), "business_question": "q", "new_reviewer_name": "A",
        })

    def test_missing_service_fails_cleanly_without_fixture(self):
        with mock.patch("reviews.runner.importlib.import_module", side_effect=ImportError):
            self.upload()
        deck = Deck.objects.get()
        self.assertEqual(deck.status, Deck.Status.FAILED)
        self.assertEqual(deck.error_code, errors.SERVICE_UNAVAILABLE)
        self.assertIsNone(deck.result)  # never silently replaced by the demo fixture

    def test_invalid_service_result_is_rejected(self):
        fake = SimpleNamespace(
            load_topline_csv=lambda path: {},
            review_deck=lambda **kw: {"schema_version": "1", "mode": "live", "findings": []},
        )
        with mock.patch("reviews.runner.importlib.import_module", return_value=fake):
            self.upload()
        deck = Deck.objects.get()
        self.assertEqual(deck.status, Deck.Status.FAILED)
        self.assertEqual(deck.error_code, errors.INVALID_RESULT)

    def test_service_error_maps_to_safe_code(self):
        class InvalidDeckError(Exception):
            pass

        def boom(**kw):
            raise InvalidDeckError("bad")

        fake = SimpleNamespace(load_topline_csv=lambda path: {}, review_deck=boom)
        with mock.patch("reviews.runner.importlib.import_module", return_value=fake):
            self.upload()
        self.assertEqual(Deck.objects.get().error_code, errors.INVALID_DECK)
