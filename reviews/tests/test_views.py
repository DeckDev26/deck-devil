"""Request-level tests: scope, upload validation, records, retry (TESTS.md)."""
from types import SimpleNamespace
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from reviews import errors
from reviews.kb import reviewer_notes_for
from reviews.models import Deck, KnowledgeBase, Reviewer, ReviewerFeedback

from .helpers import TempUploadsMixin, pptx_upload


def make_deck(reviewer, workspace_key="demo", status=Deck.Status.READY, **kwargs):
    return Deck.objects.create(
        workspace_key=workspace_key, title=kwargs.pop("title", "Live subsidy"),
        private_file=pptx_upload(), business_question="Should we scale the Live campaign?",
        reviewer=reviewer, status=status, **kwargs,
    )


def record_data(**overrides):
    data = {"presented_on": "2026-12-08", "session_type": "leadership_review",
            "note": "Ask whether Live gained at Video's expense"}
    data.update(overrides)
    return data


class PagesTests(TempUploadsMixin, TestCase):
    def test_every_page_renders(self):
        a = Reviewer.objects.create(workspace_key="demo", name="A")
        deck = make_deck(a)
        urls = [
            reverse("reviews:home"), reverse("reviews:history"), reverse("reviews:reviewers"),
            reverse("reviews:reviewer_detail", args=[a.pk]), reverse("reviews:kb_list"),
            reverse("reviews:help"),
        ] + [f"{reverse('reviews:deck_detail', args=[deck.pk])}?tab={t}"
             for t in ("questions", "records", "file")]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_app_name(self):
        self.assertContains(self.client.get(reverse("reviews:help")), "Deck Devil")


class UploadTests(TempUploadsMixin, TestCase):
    def post_deck(self, **overrides):
        data = {
            "deck_file": pptx_upload(slides=3),
            "business_question": "Should we scale the Live campaign?",
            "reviewer": "Reviewer A",
        }
        data.update(overrides)
        return self.client.post(reverse("reviews:deck_create"), data)

    def test_home_has_upload_form(self):
        res = self.client.get(reverse("reviews:home"))
        self.assertContains(res, 'name="deck_file"')
        self.assertContains(res, 'name="business_question"')

    def test_home_recent_decks_newest_first_with_time(self):
        self.post_deck(title="Older deck")
        self.post_deck(title="Newer deck")
        older = Deck.objects.get(title="Older deck")
        ReviewerFeedback.objects.create(deck=older, reviewer=older.reviewer, presented_on="2026-12-01")
        res = self.client.get(reverse("reviews:home"))
        self.assertEqual([d.title for d in res.context["recent_decks"]], ["Newer deck", "Older deck"])
        self.assertContains(res, " WIB</span>")

    def test_valid_upload_creates_ready_demo_deck(self):
        res = self.post_deck(title="Live subsidy Nov", category="Campaign", reviewer_role="Director")
        deck = Deck.objects.get()
        self.assertRedirects(res, f"{reverse('reviews:deck_detail', args=[deck.pk])}?tab=questions")
        self.assertEqual(deck.status, Deck.Status.READY)
        self.assertTrue(deck.is_demo)
        self.assertEqual((deck.title, deck.category, deck.slide_count), ("Live subsidy Nov", "Campaign", 3))
        self.assertEqual(deck.original_filename, "Live subsidy.pptx")
        self.assertEqual(deck.reviewer.role, "Director")
        self.assertContains(self.client.get(res.url), "Demo fixture")

    def test_title_defaults_to_file_name(self):
        self.post_deck()
        self.assertEqual(Deck.objects.get().title, "Live subsidy")

    def test_new_reviewer_name_reuses_existing(self):
        existing = Reviewer.objects.create(workspace_key="demo", name="Reviewer A")
        self.post_deck(reviewer="  reviewer   a ")
        self.assertEqual(Reviewer.objects.count(), 1)
        self.assertEqual(Deck.objects.get().reviewer, existing)

    def test_rejects_non_pptx_archive_and_keeps_fields(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        res = self.post_deck(deck_file=SimpleUploadedFile("deck.pptx", b"not a zip"))
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Deck.objects.exists())
        self.assertContains(res, "Should we scale the Live campaign?", status_code=400)

    def test_rejects_macro_and_pptm(self):
        self.assertEqual(self.post_deck(deck_file=pptx_upload(macro=True)).status_code, 400)
        self.assertEqual(self.post_deck(deck_file=pptx_upload(name="d.pptm")).status_code, 400)
        self.assertFalse(Deck.objects.exists())

    @override_settings(DECK_MAX_SLIDES=2)
    def test_rejects_too_many_slides(self):
        self.assertEqual(self.post_deck(deck_file=pptx_upload(slides=3)).status_code, 400)

    def test_requires_reviewer_and_question(self):
        self.assertEqual(self.post_deck(reviewer="").status_code, 400)
        self.assertEqual(self.post_deck(business_question="  ").status_code, 400)

    def test_reviewer_name_never_resolves_to_another_workspace(self):
        outsider = Reviewer.objects.create(workspace_key="other", name="Outsider")
        res = self.post_deck(reviewer="Outsider")
        self.assertEqual(res.status_code, 302)
        deck = Deck.objects.get()
        self.assertNotEqual(deck.reviewer, outsider)
        self.assertEqual(deck.reviewer.workspace_key, "demo")

    def test_uses_charles_design_assets(self):
        res = self.client.get(reverse("reviews:home"))
        self.assertContains(res, "reviews/app.css")
        self.assertContains(res, "reviews/app.js")
        self.assertContains(res, 'list="id_reviewer-options"')

    def test_upload_error_keeps_typed_fields(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        res = self.post_deck(deck_file=SimpleUploadedFile("deck.ppt", b"x"), title="Keep me")
        self.assertEqual(res.status_code, 400)
        self.assertContains(res, 'value="Keep me"', status_code=400)
        self.assertContains(res, 'value="Reviewer A"', status_code=400)


class DeckFilesTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.a = Reviewer.objects.create(workspace_key="demo", name="A")

    def test_search_and_counts(self):
        make_deck(self.a, title="Live subsidy")
        make_deck(self.a, title="Video plan")
        res = self.client.get(reverse("reviews:history"), {"q": "video"})
        self.assertContains(res, "Video plan")
        self.assertNotContains(res, "Live subsidy")
        self.assertEqual(res.context["deck_count"], 2)

    def test_only_own_workspace(self):
        b = Reviewer.objects.create(workspace_key="other", name="B")
        make_deck(b, workspace_key="other", title="Secret other deck")
        self.assertNotContains(self.client.get(reverse("reviews:history")), "Secret other deck")

    def test_empty_state(self):
        self.assertContains(self.client.get(reverse("reviews:history")), "Belum ada deck")

    def test_unknown_deck_is_404(self):
        self.assertEqual(self.client.get(reverse("reviews:deck_detail", args=[999])).status_code, 404)

    def test_number_check_and_demo_label_on_deck_page(self):
        from reviews.demo_fixture import demo_result

        deck = make_deck(self.a, result=demo_result())
        res = self.client.get(reverse("reviews:deck_detail", args=[deck.pk]))
        self.assertContains(res, "Number check")
        self.assertContains(res, "angka cocok")
        self.assertContains(res, "Demo fixture")
        self.assertContains(res, "Belum dibahas")


class ScopeTests(TempUploadsMixin, TestCase):
    def test_other_workspace_objects_are_404(self):
        outsider = Reviewer.objects.create(workspace_key="other", name="X")
        deck = make_deck(outsider, workspace_key="other")
        record = ReviewerFeedback.objects.create(deck=deck, reviewer=outsider, note="n")
        self.assertEqual(self.client.get(reverse("reviews:deck_detail", args=[deck.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("reviews:feedback_edit", args=[record.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("reviews:reviewer_detail", args=[outsider.pk])).status_code, 404)
        for name in ("deck_feedback", "deck_retry"):
            res = self.client.post(reverse(f"reviews:{name}", args=[deck.pk]), record_data())
            self.assertEqual(res.status_code, 404)
        self.assertEqual(ReviewerFeedback.objects.count(), 1)


class PresentationRecordTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.a = Reviewer.objects.create(workspace_key="demo", name="Reviewer A")
        self.b = Reviewer.objects.create(workspace_key="demo", name="Reviewer B")
        self.deck = make_deck(self.a, result={"findings": [{"question": "q"}]})

    def post_record(self, **overrides):
        return self.client.post(reverse("reviews:deck_feedback", args=[self.deck.pk]),
                                record_data(**overrides))

    def test_record_can_use_another_reviewer_and_creates_their_kb(self):
        res = self.post_record(reviewer="Reviewer B")
        self.assertRedirects(res, f"{reverse('reviews:deck_detail', args=[self.deck.pk])}?tab=records")
        record = ReviewerFeedback.objects.get()
        self.assertEqual((record.reviewer, record.session_type), (self.b, "leadership_review"))
        kb = KnowledgeBase.objects.get(reviewer=self.b)
        self.assertEqual(kb.version_number, 1)
        self.assertEqual(kb.content["items"][0]["text"], record.note)
        self.deck.refresh_from_db()
        self.assertEqual(self.deck.result, {"findings": [{"question": "q"}]})  # AI result untouched

    def test_new_reviewer_from_record(self):
        self.post_record(reviewer="Maya Chen", reviewer_role="Head of Product")
        maya = Reviewer.objects.get(name="Maya Chen")
        self.assertEqual(maya.role, "Head of Product")
        self.assertTrue(KnowledgeBase.objects.filter(reviewer=maya).exists())

    def test_record_output_is_escaped(self):
        res = self.post_record(reviewer="<script>x</script>", note=" ")
        self.assertEqual(res.status_code, 400)
        self.assertNotContains(res, "<script>x</script>", status_code=400)
        self.assertContains(res, "&lt;script&gt;x&lt;/script&gt;", status_code=400)

    def test_invalid_record_is_rejected(self):
        self.assertEqual(self.post_record(note=" ", reviewer="Reviewer A").status_code, 400)
        self.assertEqual(self.post_record(presented_on="2999-01-01", reviewer="Reviewer A").status_code, 400)
        self.assertEqual(self.post_record().status_code, 400)  # no reviewer
        self.assertFalse(ReviewerFeedback.objects.exists())

    def test_edit_record_updates_kb_as_new_version(self):
        self.post_record(reviewer="Reviewer A")
        record = ReviewerFeedback.objects.get()
        res = self.client.post(reverse("reviews:feedback_edit", args=[record.pk]),
                               record_data(reviewer="Reviewer A", note="Edited note"))
        self.assertEqual(res.status_code, 302)
        kb = KnowledgeBase.objects.get(reviewer=self.a)
        self.assertEqual(kb.version_number, 2)
        self.assertEqual([i["text"] for i in kb.content["items"]], ["Edited note"])
        self.assertEqual(kb.versions.get(number=1).content["items"][0]["text"], record_data()["note"])

    def test_moving_record_to_another_reviewer_moves_kb_item(self):
        self.post_record(reviewer="Reviewer A")
        record = ReviewerFeedback.objects.get()
        self.client.post(reverse("reviews:feedback_edit", args=[record.pk]),
                         record_data(reviewer="Reviewer B"))
        self.assertEqual(KnowledgeBase.objects.get(reviewer=self.a).content["items"], [])
        self.assertEqual(len(KnowledgeBase.objects.get(reviewer=self.b).content["items"]), 1)

    def test_notes_reach_same_reviewer_only(self):
        self.post_record(reviewer="Reviewer A")
        new_a, new_b = make_deck(self.a), make_deck(self.b)
        self.assertEqual([n["text"] for n in reviewer_notes_for(new_a)], [record_data()["note"]])
        self.assertEqual(reviewer_notes_for(new_b), [])


class ReviewerPageTests(TempUploadsMixin, TestCase):
    def test_counts_latest_and_edit(self):
        a = Reviewer.objects.create(workspace_key="demo", name="Maya")
        d1, d2 = make_deck(a), make_deck(a)
        ReviewerFeedback.objects.create(deck=d1, reviewer=a, note="old", presented_on="2026-12-01")
        ReviewerFeedback.objects.create(deck=d2, reviewer=a, note="newest", presented_on="2026-12-08")
        res = self.client.get(reverse("reviews:reviewers"))
        row = res.context["reviewers"][0]
        self.assertEqual((row.record_count, row.decks_reviewed), (2, 2))
        self.assertEqual(row.latest_feedback.note, "newest")
        res = self.client.post(reverse("reviews:reviewer_detail", args=[a.pk]),
                               {"name": "Maya Chen", "role": "Head of Product"})
        self.assertEqual(res.status_code, 302)
        a.refresh_from_db()
        self.assertEqual((a.name, a.role), ("Maya Chen", "Head of Product"))

    def test_rename_cannot_clash(self):
        a = Reviewer.objects.create(workspace_key="demo", name="A")
        Reviewer.objects.create(workspace_key="demo", name="B")
        res = self.client.post(reverse("reviews:reviewer_detail", args=[a.pk]), {"name": "b"})
        self.assertEqual(res.status_code, 400)


class RetryTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.a = Reviewer.objects.create(workspace_key="demo", name="A")

    def test_retry_failed_deck_updates_same_row(self):
        deck = make_deck(self.a, status=Deck.Status.FAILED, error_code=errors.PROVIDER_FAILED)
        self.client.post(reverse("reviews:deck_retry", args=[deck.pk]))
        self.assertEqual(Deck.objects.count(), 1)
        deck.refresh_from_db()
        self.assertEqual((deck.status, deck.error_code), (Deck.Status.READY, None))

    def test_retry_ignored_when_not_failed(self):
        deck = make_deck(self.a, status=Deck.Status.PROCESSING)
        self.client.post(reverse("reviews:deck_retry", args=[deck.pk]))
        deck.refresh_from_db()
        self.assertEqual(deck.status, Deck.Status.PROCESSING)


@override_settings(DECK_REVIEW_MODE="service")
class ServiceModeTests(TempUploadsMixin, TestCase):
    def upload(self):
        return self.client.post(reverse("reviews:deck_create"), {
            "deck_file": pptx_upload(), "business_question": "q", "reviewer": "A",
        })

    def test_missing_service_fails_cleanly_without_fixture(self):
        with mock.patch("reviews.runner.importlib.import_module", side_effect=ImportError):
            self.upload()
        deck = Deck.objects.get()
        self.assertEqual((deck.status, deck.error_code), (Deck.Status.FAILED, errors.SERVICE_UNAVAILABLE))
        self.assertIsNone(deck.result)

    def test_service_gets_kb_inputs(self):
        seen = {}

        def review_deck(**kwargs):
            seen.update(kwargs)
            return {"schema_version": "1", "mode": "live", "findings": [{"question": "q"}],
                    "topline_checks": [], "warnings": []}

        fake = SimpleNamespace(load_topline_rows=lambda rows: {"n": len(rows)}, review_deck=review_deck)
        with mock.patch("reviews.runner.importlib.import_module", return_value=fake):
            self.upload()
        self.assertEqual(Deck.objects.get().status, Deck.Status.READY)
        self.assertGreater(seen["topline_rows"]["n"], 0)  # seeded synthetic topline KB
        self.assertEqual({src["library"] for src in seen["public_sources"]},
                         {"macro", "shopee", "content", "competitor"})
        self.assertEqual(seen["reviewer_notes"], [])

    def test_invalid_service_result_is_rejected(self):
        fake = SimpleNamespace(
            load_topline_rows=lambda rows: {},
            review_deck=lambda **kw: {"schema_version": "1", "mode": "live", "findings": []},
        )
        with mock.patch("reviews.runner.importlib.import_module", return_value=fake):
            self.upload()
        self.assertEqual(Deck.objects.get().error_code, errors.INVALID_RESULT)

    def test_service_error_maps_to_safe_code(self):
        class InvalidDeckError(Exception):
            pass

        def boom(**kw):
            raise InvalidDeckError("bad")

        fake = SimpleNamespace(load_topline_rows=lambda rows: {}, review_deck=boom)
        with mock.patch("reviews.runner.importlib.import_module", return_value=fake):
            self.upload()
        self.assertEqual(Deck.objects.get().error_code, errors.INVALID_DECK)


class BreadcrumbTests(TempUploadsMixin, TestCase):
    def crumbs(self, url):
        html = self.client.get(url).content.decode()
        start = html.index('aria-label="Breadcrumb"')
        return html[start:html.index("</nav>", start)]

    def test_deck_records_trail(self):
        deck = make_deck(Reviewer.objects.create(workspace_key="demo", name="A"), title="MCN plan")
        trail = self.crumbs(f"{reverse('reviews:deck_detail', args=[deck.pk])}?tab=records")
        self.assertIn(f'href="{reverse("reviews:history")}"', trail)
        self.assertIn(">Deck files</a>", trail)
        self.assertIn(">MCN plan</a>", trail)
        self.assertIn('<strong aria-current="page">Records</strong>', trail)
        self.assertLess(trail.index("Deck files"), trail.index("MCN plan"))

    def test_kb_version_trail(self):
        kb = KnowledgeBase.objects.filter(kind="macro").first()
        trail = self.crumbs(reverse("reviews:kb_version", args=[kb.pk, kb.version_number]))
        self.assertIn(">KB</a>", trail)
        self.assertIn(f">{kb.name}</a>", trail)
        self.assertIn(f"v{kb.version_number}</strong>", trail)

    def test_sidebar_note_removed(self):
        self.assertNotContains(self.client.get(reverse("reviews:home")), "A little more prepared")

    def test_account_placeholder_and_no_demo_caption(self):
        res = self.client.get(reverse("reviews:home"))
        self.assertContains(res, 'data-account-toggle')
        self.assertContains(res, "Business Intelligence Analyst")
        self.assertContains(res, ">Log out</button>")
        self.assertNotContains(res, "data sintetis")
