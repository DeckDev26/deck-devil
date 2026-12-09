"""Knowledge base: defaults, versions, restore, manual edit, archive (CONTRACTS.md v0.2)."""
from django.test import TestCase
from django.urls import reverse

from reviews import kb as kb_ops
from reviews.models import Deck, KnowledgeBase, KnowledgeBaseVersion, Reviewer, ReviewerFeedback

from .helpers import TempUploadsMixin, pptx_upload

CARD = {
    "card_id": "macro-bi-rate", "title": "BI rate held", "topic": "rates", "market": "Indonesia",
    "published_date": "2026-11-20", "source_url": "https://example.org/bi",
    "summary": "Central bank kept the policy rate.", "implication": "Financing cost stable.",
}


class DefaultKBTests(TestCase):
    def test_four_defaults_created_once_with_seeded_topline(self):
        kb_ops.ensure_default_kbs("demo")
        kb_ops.ensure_default_kbs("demo")
        kinds = sorted(KnowledgeBase.objects.values_list("kind", flat=True))
        self.assertEqual(kinds, ["competitor", "macro", "shopee", "topline"])
        topline = KnowledgeBase.objects.get(kind="topline")
        rows = topline.content["rows"]
        live = {(r["month"], r["metric"]): r["value"] for r in rows if r["scope"] == "live"}
        self.assertEqual(live[("2025-11", "avg_daily_orders")], "1000")
        self.assertEqual(live[("2026-11", "avg_daily_orders")], "1120")
        self.assertEqual(topline.version_number, 1)

    def test_defaults_cannot_be_archived(self):
        kb = kb_ops.ensure_default_kbs("demo")[0]
        with self.assertRaises(kb_ops.KBError):
            kb_ops.archive(kb, typed_name=kb.name, reason="no longer needed here")


class VersionTests(TestCase):
    def setUp(self):
        kb_ops.ensure_default_kbs("demo")
        self.kb = KnowledgeBase.objects.get(kind="macro")

    def test_each_change_is_a_new_immutable_version(self):
        kb_ops.create_version(self.kb, {"cards": [CARD]}, source="manual_edit", expected_number=1)
        self.assertEqual(self.kb.version_number, 2)
        v1 = self.kb.versions.get(number=1)
        self.assertEqual(v1.content, {"cards": []})
        with self.assertRaises(ValueError):
            v1.save()
        with self.assertRaises(ValueError):
            v1.delete()

    def test_stale_edit_is_rejected(self):
        kb_ops.create_version(self.kb, {"cards": [CARD]}, source="manual_edit", expected_number=1)
        with self.assertRaises(kb_ops.StaleVersionError):
            kb_ops.create_version(self.kb, {"cards": []}, source="manual_edit", expected_number=1)

    def test_restore_copies_old_content_into_new_version(self):
        kb_ops.create_version(self.kb, {"cards": [CARD]}, source="manual_edit")
        version = kb_ops.restore_version(self.kb, 1)
        self.assertEqual((version.number, version.restored_from_number), (3, 1))
        self.assertEqual(self.kb.content, {"cards": []})
        self.assertEqual(self.kb.versions.count(), 3)

    def test_card_validation(self):
        for bad in ({**CARD, "source_url": "ftp://x"}, {**CARD, "published_date": "Nov 2026"},
                    {**CARD, "summary": ""}, {**CARD, "card_id": "Bad ID"}):
            with self.subTest(bad=bad), self.assertRaises(kb_ops.KBError):
                kb_ops.create_version(self.kb, {"cards": [bad]}, source="manual_edit")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.create_version(self.kb, {"cards": [CARD, CARD]}, source="manual_edit")

    def test_topline_validation(self):
        topline = KnowledgeBase.objects.get(kind="topline")
        row = {"month": "2026-11", "scope": "live", "metric": "avg_daily_orders", "value": "1120", "unit": "orders/day"}
        for bad in ({**row, "value": "abc"}, {**row, "month": "2026-13"}, {**row, "scope": "tv"}):
            with self.subTest(bad=bad), self.assertRaises(kb_ops.KBError):
                kb_ops.create_version(topline, {"rows": [bad]}, source="manual_edit")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.create_version(topline, {"rows": [row, row]}, source="manual_edit")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.create_version(topline, {"rows": [row, {**row, "month": "2026-10", "unit": "orders"}]},
                                  source="manual_edit")


class KBViewTests(TempUploadsMixin, TestCase):
    def setUp(self):
        kb_ops.ensure_default_kbs("demo")
        self.macro = KnowledgeBase.objects.get(kind="macro")
        self.reviewer = Reviewer.objects.create(workspace_key="demo", name="Maya")
        deck = Deck.objects.create(workspace_key="demo", title="Live", private_file=pptx_upload(),
                                   business_question="q", reviewer=self.reviewer)
        self.record = ReviewerFeedback.objects.create(deck=deck, reviewer=self.reviewer, note="From meeting")
        kb_ops.sync_feedback(self.record, created=True)
        self.rkb = KnowledgeBase.objects.get(reviewer=self.reviewer)

    def card_post(self, expected, **card):
        data = {"expected_version": expected, "change_note": "add card",
                "cards-TOTAL_FORMS": "1", "cards-INITIAL_FORMS": "0",
                "cards-MIN_NUM_FORMS": "0", "cards-MAX_NUM_FORMS": "1000"}
        data.update({f"cards-0-{k}": v for k, v in {**CARD, **card}.items()})
        return self.client.post(reverse("reviews:kb_edit", args=[self.macro.pk]), data)

    def test_pages_render(self):
        for kb in KnowledgeBase.objects.all():
            for url in (reverse("reviews:kb_detail", args=[kb.pk]), reverse("reviews:kb_edit", args=[kb.pk]),
                        reverse("reviews:kb_version", args=[kb.pk, 1])):
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_manual_card_edit_creates_version(self):
        res = self.card_post(1)
        self.assertRedirects(res, reverse("reviews:kb_detail", args=[self.macro.pk]))
        self.macro.refresh_from_db()
        self.assertEqual((self.macro.version_number, self.macro.content["cards"][0]["card_id"]), (2, "macro-bi-rate"))

    def test_stale_manual_edit_does_not_overwrite(self):
        self.card_post(1)
        res = self.card_post(1, title="Other title")
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertEqual(self.macro.version_number, 2)
        self.assertEqual(self.macro.content["cards"][0]["title"], "BI rate held")

    def test_topline_csv_edit(self):
        topline = KnowledgeBase.objects.get(kind="topline")
        csv_text = "month,scope,metric,value,unit\n2026-11,live,avg_daily_orders,1120,orders/day"
        res = self.client.post(reverse("reviews:kb_edit", args=[topline.pk]),
                               {"expected_version": 1, "csv_text": csv_text})
        self.assertEqual(res.status_code, 302)
        topline.refresh_from_db()
        self.assertEqual(len(topline.content["rows"]), 1)
        bad = self.client.post(reverse("reviews:kb_edit", args=[topline.pk]),
                               {"expected_version": 2, "csv_text": "a,b\n1,2"})
        self.assertEqual(bad.status_code, 400)

    def test_reviewer_manual_item_survives_feedback_edit(self):
        data = {"expected_version": 1, "items-TOTAL_FORMS": "2", "items-INITIAL_FORMS": "1",
                "items-MIN_NUM_FORMS": "0", "items-MAX_NUM_FORMS": "1000"}
        for k, v in self.rkb.content["items"][0].items():
            data[f"items-0-{k}"] = "" if v is None else v
        data["items-1-text"] = "Always asks about channel shift"
        self.assertEqual(self.client.post(reverse("reviews:kb_edit", args=[self.rkb.pk]), data).status_code, 302)
        self.record.note = "Updated meeting note"
        self.record.save()
        kb_ops.sync_feedback(self.record, created=False)
        self.rkb.refresh_from_db()
        texts = sorted(i["text"] for i in self.rkb.content["items"])
        self.assertEqual(texts, ["Always asks about channel shift", "Updated meeting note"])
        self.assertEqual(self.rkb.version_number, 3)

    def test_restore_view(self):
        self.card_post(1)
        res = self.client.post(reverse("reviews:kb_restore", args=[self.macro.pk, 1]), {"expected_version": 2})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertEqual((self.macro.version_number, self.macro.content), (3, {"cards": []}))

    def test_archive_requires_exact_name_and_reason(self):
        url = reverse("reviews:kb_archive", args=[self.rkb.pk])
        self.assertEqual(self.client.post(url, {"typed_name": "kb maya", "reason": "duplicate reviewer"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"typed_name": self.rkb.name, "reason": "short"}).status_code, 400)
        res = self.client.post(url, {"typed_name": self.rkb.name, "reason": "Duplicate of another reviewer"})
        self.assertRedirects(res, reverse("reviews:kb_list"))
        self.rkb.refresh_from_db()
        self.assertTrue(self.rkb.is_archived)
        self.assertEqual(KnowledgeBaseVersion.objects.filter(kb=self.rkb).count(), 1)  # nothing deleted
        deck = Deck.objects.get()
        self.assertEqual(kb_ops.reviewer_notes_for(deck), [])  # archived KB not sent to AI
        self.client.post(reverse("reviews:kb_unarchive", args=[self.rkb.pk]))
        self.rkb.refresh_from_db()
        self.assertFalse(self.rkb.is_archived)
        self.assertEqual(len(kb_ops.reviewer_notes_for(deck)), 1)

    def test_default_kb_archive_page_redirects(self):
        res = self.client.post(reverse("reviews:kb_archive", args=[self.macro.pk]),
                               {"typed_name": self.macro.name, "reason": "should not work at all"})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertFalse(self.macro.is_archived)

    def test_other_workspace_kb_is_404(self):
        kb_ops.ensure_default_kbs("other")
        other = KnowledgeBase.objects.get(workspace_key="other", kind="macro")
        self.assertEqual(self.client.get(reverse("reviews:kb_detail", args=[other.pk])).status_code, 404)

    def test_public_sources_shape(self):
        self.card_post(1)
        sources = kb_ops.public_sources_for("demo")
        self.assertEqual(sources[0]["id"], "macro-bi-rate")
        self.assertEqual(sources[0]["library"], "macro")
