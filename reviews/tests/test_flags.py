"""Flagging AI questions, bilingual questions and the deck page states."""
from django.test import TestCase
from django.urls import reverse

from reviews.demo_fixture import demo_result
from reviews.kb import reviewer_notes_for
from reviews.models import Deck, KnowledgeBase, QuestionFlag, Reviewer
from reviews.services.errors import InvalidProviderResponse
from reviews.services.review import validate_findings

from .helpers import TempUploadsMixin, pptx_upload


def make_deck(reviewer, workspace_key="demo", **kwargs):
    defaults = {"status": Deck.Status.READY, "result": demo_result()}
    defaults.update(kwargs)
    return Deck.objects.create(workspace_key=workspace_key, title="Live subsidy", private_file=pptx_upload(),
                               business_question="Scale Live?", reviewer=reviewer, **defaults)


class FlagTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.reviewer = Reviewer.objects.create(workspace_key="demo", name="Director")
        self.deck = make_deck(self.reviewer)

    def flag(self, n=1, **data):
        payload = {"reason": "not_relevant", "comment": "We never run Live without Video."}
        payload.update(data)
        return self.client.post(reverse("reviews:question_flag", args=[self.deck.pk, n]), payload)

    def test_flag_saves_and_teaches_reviewer_kb(self):
        res = self.flag()
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res.url.endswith("#q-1"))
        flag = QuestionFlag.objects.get()
        self.assertEqual((flag.finding_index, flag.reason), (1, "not_relevant"))
        kb = KnowledgeBase.objects.get(reviewer=self.reviewer)
        item = kb.content["items"][0]
        self.assertEqual(item["origin"], "flag")
        self.assertIn("Tidak relevan", item["text"])
        self.assertIn("We never run Live without Video.", item["text"])
        notes = reviewer_notes_for(make_deck(self.reviewer))
        self.assertEqual(notes[0]["origin"], "flag")   # the next review's AI sees it as a flag

    def test_page_shows_flag_and_unflag_removes_note(self):
        self.flag()
        page = self.client.get(reverse("reviews:deck_detail", args=[self.deck.pk]))
        self.assertContains(page, "Ditandai: Tidak relevan")
        kb = KnowledgeBase.objects.get(reviewer=self.reviewer)
        version_after_flag = kb.version_number
        res = self.client.post(reverse("reviews:question_unflag", args=[self.deck.pk, 1]))
        self.assertEqual(res.status_code, 302)
        self.assertFalse(QuestionFlag.objects.exists())
        kb.refresh_from_db()
        self.assertEqual(kb.content["items"], [])
        self.assertEqual(kb.version_number, version_after_flag + 1)   # history kept

    def test_reason_required_and_one_flag_per_question(self):
        self.flag(reason="")
        self.assertFalse(QuestionFlag.objects.exists())
        self.flag()
        self.flag(reason="too_vague")
        self.assertEqual(QuestionFlag.objects.count(), 1)

    def test_out_of_range_and_other_workspace_are_404(self):
        self.assertEqual(self.flag(n=99).status_code, 404)
        outsider = Reviewer.objects.create(workspace_key="other", name="X")
        other = make_deck(outsider, workspace_key="other")
        res = self.client.post(reverse("reviews:question_flag", args=[other.pk, 1]), {"reason": "other"})
        self.assertEqual(res.status_code, 404)


class DeckPageStateTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.reviewer = Reviewer.objects.create(workspace_key="demo", name="Director")

    def test_ready_failed_colours_notes_and_language(self):
        deck = make_deck(self.reviewer)
        page = self.client.get(reverse("reviews:deck_detail", args=[deck.pk]))
        self.assertContains(page, "summary--ready")
        self.assertContains(page, 'class="notes"')
        self.assertContains(page, 'data-set-lang="en"')
        self.assertContains(page, "Setelah subsidi, apakah kita masih untung")   # Indonesian text
        self.assertContains(page, "After the subsidy, do we still make money")   # English text
        self.assertContains(page, "Wajib dijawab")                               # friendly priority
        failed = make_deck(self.reviewer, status=Deck.Status.FAILED, result=None, error_code="provider_failed")
        self.assertContains(self.client.get(reverse("reviews:deck_detail", args=[failed.pk])), "summary--failed")


class BilingualValidationTests(TestCase):
    BASE = {"category": "economics", "priority": "high", "question": "Q?", "decision_impact": "I",
            "evidence_needed": "E", "anchor_kind": "not_covered", "slide_no": None, "claim_excerpt": None,
            "source_ids": []}
    SLIDES = [{"number": 1, "title": "", "text": ""}]

    def test_indonesian_block_is_kept_and_optional(self):
        with_id = {**self.BASE, "indonesian": {"question": "P?", "decision_impact": "D", "evidence_needed": "B"}}
        out = validate_findings({"findings": [with_id]}, slides=self.SLIDES, allowed_source_ids=set())
        self.assertEqual(out[0]["indonesian"]["question"], "P?")
        out = validate_findings({"findings": [self.BASE]}, slides=self.SLIDES, allowed_source_ids=set())
        self.assertIsNone(out[0]["indonesian"])

    def test_bad_indonesian_block_rejected(self):
        bad = {**self.BASE, "indonesian": {"question": 3}}
        with self.assertRaises(InvalidProviderResponse):
            validate_findings({"findings": [bad]}, slides=self.SLIDES, allowed_source_ids=set())
