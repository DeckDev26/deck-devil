from django.db import IntegrityError
from django.test import TestCase

from reviews.models import Deck, Reviewer, ReviewerFeedback

from .helpers import TempUploadsMixin, pptx_upload


class ReviewerTests(TestCase):
    def test_duplicate_normalized_name_reuses_reviewer(self):
        first = Reviewer.get_or_create_by_name("demo", "Reviewer A")
        again = Reviewer.get_or_create_by_name("demo", "  reviewer   a ")
        self.assertEqual(first.pk, again.pk)
        self.assertEqual(Reviewer.objects.count(), 1)

    def test_same_name_allowed_in_another_workspace(self):
        a = Reviewer.get_or_create_by_name("demo", "Reviewer A")
        b = Reviewer.get_or_create_by_name("other", "Reviewer A")
        self.assertNotEqual(a.pk, b.pk)

    def test_unique_constraint(self):
        Reviewer.objects.create(workspace_key="demo", name="Reviewer A")
        with self.assertRaises(IntegrityError):
            Reviewer.objects.create(workspace_key="demo", name="REVIEWER A")


class FeedbackTests(TempUploadsMixin, TestCase):
    def test_feedback_reviewer_is_derived_from_deck(self):
        a = Reviewer.objects.create(workspace_key="demo", name="A")
        b = Reviewer.objects.create(workspace_key="demo", name="B")
        deck = Deck.objects.create(
            workspace_key="demo", title="d", private_file=pptx_upload(),
            business_question="q", reviewer=a,
        )
        fb = ReviewerFeedback(deck=deck, note="n")
        fb.reviewer = b  # ignored: always taken from the deck
        fb.save()
        self.assertEqual(fb.reviewer_id, a.pk)
