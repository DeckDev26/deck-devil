"""Knowledge base: seeding, documents, versions, restore, manual edit, archive (CONTRACTS.md)."""
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse

from reviews import kb as kb_ops
from reviews.kb_loader import load_docs
from reviews.models import Deck, KnowledgeBase, KnowledgeBaseVersion, Reviewer, ReviewerFeedback

from .helpers import TempUploadsMixin, pptx_upload

DOC = {"doc_id": "macro-kb/test-rates", "title": "Rates note", "as_of": "2026-12-09",
       "source": "https://example.org/bi", "body": "## Rates\nPolicy rate held in the demo world."}


class SeedTests(TestCase):
    """The data migration seeds the demo workspace from kb-deck-devil-synthetic/."""

    def test_five_defaults_seeded_on_migrate(self):
        kinds = sorted(KnowledgeBase.objects.filter(workspace_key="demo").values_list("kind", flat=True))
        self.assertEqual(kinds, ["competitor", "content", "macro", "shopee", "topline"])
        for kb in KnowledgeBase.objects.filter(workspace_key="demo"):
            with self.subTest(kind=kb.kind):
                self.assertGreaterEqual(kb.version_number, 1)
                self.assertGreater(kb.entry_count, 0)
                self.assertEqual(kb.current_version.source, "seed")

    def test_seeded_docs_match_safe_folder(self):
        content = KnowledgeBase.objects.get(workspace_key="demo", kind="content")
        expected = load_docs(Path(settings.DEFAULT_KB_DIR) / "content-creator-kb")
        self.assertEqual([d["doc_id"] for d in content.content["docs"]],
                         [d["doc_id"] for d in expected["docs"]])
        self.assertTrue(all(d["doc_id"].startswith("content-creator-kb/") for d in content.content["docs"]))

    def test_topline_is_synthetic_monthly_usd(self):
        rows = KnowledgeBase.objects.get(workspace_key="demo", kind="topline").content["rows"]
        metrics = {r["metric"] for r in rows}
        self.assertEqual(metrics, {"avg_daily_orders", "avg_daily_gmv"})
        self.assertEqual({r["unit"] for r in rows if r["metric"] == "avg_daily_gmv"}, {"USD/day"})
        self.assertEqual({r["scope"] for r in rows}, {"platform", "live", "video", "external_affiliate"})

    def test_reseed_is_idempotent_and_versioned(self):
        report = kb_ops.seed_default_kbs("demo")
        self.assertEqual(set(report.values()), {"unchanged"})
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(settings.DEFAULT_KB_DIR, tmp / "kb", dirs_exist_ok=True)
            (tmp / "kb" / "content-creator-kb" / "99_extra.md").write_text("# Extra\nNew demo note.", encoding="utf-8")
            report = kb_ops.seed_default_kbs("demo", root=tmp / "kb")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(report["content"], "updated")
        content = KnowledgeBase.objects.get(workspace_key="demo", kind="content")
        self.assertEqual(content.version_number, 2)
        self.assertEqual(content.versions.get(number=1).source, "seed")  # old version kept

    def test_new_workspace_is_seeded_on_first_use(self):
        kb_ops.ensure_default_kbs("other")
        self.assertEqual(KnowledgeBase.objects.filter(workspace_key="other").count(), 5)

    @override_settings(DEFAULT_KB_DIR=Path(tempfile.gettempdir()) / "no-such-kb-folder")
    def test_missing_folder_still_creates_empty_defaults(self):
        report = kb_ops.seed_default_kbs("empty")
        self.assertEqual(set(report.values()), {"missing"})
        self.assertEqual(KnowledgeBase.objects.filter(workspace_key="empty").count(), 5)

    def test_defaults_cannot_be_archived(self):
        kb = KnowledgeBase.objects.get(workspace_key="demo", kind="macro")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.archive(kb, typed_name=kb.name, reason="no longer needed here")


class VersionTests(TestCase):
    def setUp(self):
        self.kb = KnowledgeBase.objects.get(workspace_key="demo", kind="macro")
        self.v = self.kb.version_number
        self.seeded = self.kb.content

    def test_each_change_is_a_new_immutable_version(self):
        kb_ops.create_version(self.kb, {"docs": [DOC]}, source="manual_edit", expected_number=self.v)
        self.assertEqual(self.kb.version_number, self.v + 1)
        first = self.kb.versions.get(number=self.v)
        self.assertEqual(first.content, self.seeded)
        with self.assertRaises(ValueError):
            first.save()
        with self.assertRaises(ValueError):
            first.delete()

    def test_stale_edit_is_rejected(self):
        kb_ops.create_version(self.kb, {"docs": [DOC]}, source="manual_edit", expected_number=self.v)
        with self.assertRaises(kb_ops.StaleVersionError):
            kb_ops.create_version(self.kb, {"docs": []}, source="manual_edit", expected_number=self.v)

    def test_restore_copies_old_content_into_new_version(self):
        kb_ops.create_version(self.kb, {"docs": [DOC]}, source="manual_edit")
        version = kb_ops.restore_version(self.kb, self.v)
        self.assertEqual((version.number, version.restored_from_number), (self.v + 2, self.v))
        self.assertEqual(self.kb.content, self.seeded)

    def test_doc_validation(self):
        for bad in ({**DOC, "doc_id": "Bad ID"}, {**DOC, "title": ""}, {**DOC, "body": " "},
                    {**DOC, "body": "x" * 60_001}):
            with self.subTest(bad=str(bad)[:50]), self.assertRaises(kb_ops.KBError):
                kb_ops.create_version(self.kb, {"docs": [bad]}, source="manual_edit")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.create_version(self.kb, {"docs": [DOC, DOC]}, source="manual_edit")

    def test_topline_validation(self):
        topline = KnowledgeBase.objects.get(workspace_key="demo", kind="topline")
        row = {"month": "2026-11", "scope": "live", "metric": "avg_daily_orders", "value": "1120", "unit": "orders/day"}
        for bad in ({**row, "value": "abc"}, {**row, "month": "2026-13"}, {**row, "scope": "tv"}):
            with self.subTest(bad=bad), self.assertRaises(kb_ops.KBError):
                kb_ops.create_version(topline, {"rows": [bad]}, source="manual_edit")
        with self.assertRaises(kb_ops.KBError):
            kb_ops.create_version(topline, {"rows": [row, row]}, source="manual_edit")


class KBViewTests(TempUploadsMixin, TestCase):
    def setUp(self):
        self.macro = KnowledgeBase.objects.get(workspace_key="demo", kind="macro")
        self.v = self.macro.version_number
        self.reviewer = Reviewer.objects.create(workspace_key="demo", name="Maya")
        deck = Deck.objects.create(workspace_key="demo", title="Live", private_file=pptx_upload(),
                                   business_question="q", reviewer=self.reviewer)
        self.record = ReviewerFeedback.objects.create(deck=deck, reviewer=self.reviewer, note="From meeting")
        kb_ops.sync_feedback(self.record, created=True)
        self.rkb = KnowledgeBase.objects.get(reviewer=self.reviewer)

    def doc_post(self, expected, docs):
        data = {"expected_version": expected, "change_note": "edit",
                "docs-TOTAL_FORMS": str(len(docs)), "docs-INITIAL_FORMS": "0",
                "docs-MIN_NUM_FORMS": "0", "docs-MAX_NUM_FORMS": "1000"}
        for i, doc in enumerate(docs):
            data.update({f"docs-{i}-{k}": v for k, v in doc.items()})
        return self.client.post(reverse("reviews:kb_edit", args=[self.macro.pk]), data)

    def test_pages_render(self):
        for kb in KnowledgeBase.objects.filter(workspace_key="demo"):
            urls = [reverse("reviews:kb_detail", args=[kb.pk]), reverse("reviews:kb_version", args=[kb.pk, 1])]
            if kb.kind == "topline":
                urls.append(reverse("reviews:kb_edit", args=[kb.pk]))
            else:
                urls.append(reverse("reviews:kb_entry_new", args=[kb.pk]))
            for url in urls:
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_bulk_editor_only_for_topline(self):
        res = self.client.get(reverse("reviews:kb_edit", args=[self.macro.pk]))
        self.assertRedirects(res, reverse("reviews:kb_detail", args=[self.macro.pk]))

    def test_edit_one_document_keeps_the_others(self):
        doc = self.macro.content["docs"][1]
        url = reverse("reviews:kb_entry_edit", args=[self.macro.pk, doc["doc_id"]])
        self.assertContains(self.client.get(url), doc["title"])
        res = self.client.post(url, {"expected_version": self.v, "title": "Growth (edited)", "as_of": "2026-12-10",
                                     "source": doc["source"], "body": "## Growth\nEdited in the demo."})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        docs = {d["doc_id"]: d for d in self.macro.content["docs"]}
        self.assertEqual(docs[doc["doc_id"]]["title"], "Growth (edited)")
        self.assertEqual(len(docs), len(self.macro.versions.get(number=self.v).content["docs"]))
        self.assertIn("Mengubah", self.macro.current_version.change_note)

    def test_add_and_remove_document_with_undo(self):
        res = self.client.post(reverse("reviews:kb_entry_new", args=[self.macro.pk]),
                               {"expected_version": self.v, "title": "Demo note", "body": "## Note\nHello."})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        new_id = next(d["doc_id"] for d in self.macro.content["docs"] if d["title"] == "Demo note")
        self.assertTrue(new_id.startswith("macro-kb/manual-demo-note-"))
        self.assertContains(self.client.get(reverse("reviews:kb_detail", args=[self.macro.pk])), ">Undo<")
        self.assertNotContains(self.client.get(reverse("reviews:kb_detail", args=[self.macro.pk])), ">Undo<")
        res = self.client.post(reverse("reviews:kb_entry_remove", args=[self.macro.pk, new_id]),
                               {"expected_version": self.v + 1})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertNotIn(new_id, [d["doc_id"] for d in self.macro.content["docs"]])
        self.client.post(reverse("reviews:kb_restore", args=[self.macro.pk, self.v + 1]),
                         {"expected_version": self.v + 2})
        self.macro.refresh_from_db()
        self.assertIn(new_id, [d["doc_id"] for d in self.macro.content["docs"]])

    def test_reviewer_note_add_edit_remove(self):
        res = self.client.post(reverse("reviews:kb_entry_new", args=[self.rkb.pk]),
                               {"expected_version": 1, "text": "Always asks about channel shift"})
        self.assertEqual(res.status_code, 302)
        self.rkb.refresh_from_db()
        manual = next(i for i in self.rkb.content["items"] if i["origin"] == "manual")
        self.client.post(reverse("reviews:kb_entry_edit", args=[self.rkb.pk, manual["key"]]),
                         {"expected_version": 2, "text": "Asks about channel shift and cost"})
        self.rkb.refresh_from_db()
        self.assertIn("Asks about channel shift and cost", [i["text"] for i in self.rkb.content["items"]])
        self.client.post(reverse("reviews:kb_entry_remove", args=[self.rkb.pk, manual["key"]]),
                         {"expected_version": 3})
        self.rkb.refresh_from_db()
        self.assertEqual([i["origin"] for i in self.rkb.content["items"]], ["feedback"])

    def test_unknown_entry_is_404_and_empty_body_rejected(self):
        self.assertEqual(self.client.get(reverse("reviews:kb_entry_edit", args=[self.macro.pk, "nope/x"])).status_code, 404)
        res = self.client.post(reverse("reviews:kb_entry_new", args=[self.macro.pk]),
                               {"expected_version": self.v, "title": "Empty", "body": "  "})
        self.assertEqual(res.status_code, 400)

    def test_history_shows_what_changed(self):
        self.doc_post(self.v, [DOC])
        res = self.client.get(reverse("reviews:kb_detail", args=[self.macro.pk]))
        latest = res.context["versions"][0]
        self.assertEqual(latest.number, self.v + 1)
        self.assertEqual(latest.changes["added"], ["Rates note"])
        self.assertGreater(len(latest.changes["removed"]), 0)

    def test_list_shows_five_defaults(self):
        res = self.client.get(reverse("reviews:kb_list"))
        self.assertEqual(len(res.context["default_kbs"]), 5)
        self.assertContains(res, "Content &amp; Creator KB")

    def test_manual_doc_edit_creates_version_and_new_doc_id(self):
        res = self.doc_post(self.v, [{k: v for k, v in DOC.items() if k != "doc_id"}])
        self.assertRedirects(res, reverse("reviews:kb_detail", args=[self.macro.pk]))
        self.macro.refresh_from_db()
        self.assertEqual(self.macro.version_number, self.v + 1)
        self.assertEqual(len(self.macro.content["docs"]), 1)
        self.assertTrue(self.macro.content["docs"][0]["doc_id"].startswith("macro-kb/manual-rates-note-"))

    def test_stale_manual_edit_does_not_overwrite(self):
        self.doc_post(self.v, [DOC])
        res = self.doc_post(self.v, [{**DOC, "title": "Other"}])
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertEqual(self.macro.version_number, self.v + 1)
        self.assertEqual(self.macro.content["docs"][0]["title"], "Rates note")

    def test_topline_csv_edit(self):
        topline = KnowledgeBase.objects.get(workspace_key="demo", kind="topline")
        tv = topline.version_number
        csv_text = "month,scope,metric,value,unit\n2026-11,live,avg_daily_orders,1120,orders/day"
        res = self.client.post(reverse("reviews:kb_edit", args=[topline.pk]),
                               {"expected_version": tv, "csv_text": csv_text})
        self.assertEqual(res.status_code, 302)
        topline.refresh_from_db()
        self.assertEqual(len(topline.content["rows"]), 1)
        bad = self.client.post(reverse("reviews:kb_edit", args=[topline.pk]),
                               {"expected_version": tv + 1, "csv_text": "a,b\n1,2"})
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
        self.assertEqual(sorted(i["text"] for i in self.rkb.content["items"]),
                         ["Always asks about channel shift", "Updated meeting note"])
        self.assertEqual(self.rkb.version_number, 3)

    def test_restore_view(self):
        self.doc_post(self.v, [DOC])
        res = self.client.post(reverse("reviews:kb_restore", args=[self.macro.pk, self.v]),
                               {"expected_version": self.v + 1})
        self.assertEqual(res.status_code, 302)
        self.macro.refresh_from_db()
        self.assertEqual(self.macro.version_number, self.v + 2)
        self.assertEqual(self.macro.content, self.macro.versions.get(number=self.v).content)

    def test_archive_requires_exact_name_and_reason(self):
        url = reverse("reviews:kb_archive", args=[self.rkb.pk])
        self.assertEqual(self.client.post(url, {"typed_name": "kb maya", "reason": "duplicate reviewer"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"typed_name": self.rkb.name, "reason": "short"}).status_code, 400)
        res = self.client.post(url, {"typed_name": self.rkb.name, "reason": "Duplicate of another reviewer"})
        self.assertRedirects(res, reverse("reviews:kb_list"))
        self.rkb.refresh_from_db()
        self.assertTrue(self.rkb.is_archived)
        self.assertEqual(KnowledgeBaseVersion.objects.filter(kb=self.rkb).count(), 1)
        deck = Deck.objects.get()
        self.assertEqual(kb_ops.reviewer_notes_for(deck), [])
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

    def test_public_sources_are_documents_of_doc_kbs(self):
        sources = kb_ops.public_sources_for("demo")
        libraries = {s["library"] for s in sources}
        self.assertEqual(libraries, {"macro", "shopee", "content", "competitor"})
        self.assertTrue(all({"id", "library", "title", "as_of", "source", "text"} <= set(s) for s in sources))
        self.assertIn("content-creator-kb/05_review_checklist", {s["id"] for s in sources})

    def test_archived_reviewer_kb_never_reaches_public_sources(self):
        ids = {s["id"] for s in kb_ops.public_sources_for("demo")}
        self.assertFalse(any(i.startswith("note-") for i in ids))
