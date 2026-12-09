from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse


class UiPagesTests(TestCase):
    def test_all_pages_render(self):
        urls = [
            reverse("reviews:upload"), reverse("reviews:history"), reverse("reviews:reviewers"),
            reverse("reviews:kb"), reverse("reviews:detail", args=[1]),
            reverse("reviews:detail", args=[1]) + "?tab=questions",
            reverse("reviews:detail", args=[1]) + "?tab=file",
            reverse("reviews:questions", args=[1]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_unknown_deck_is_404(self):
        self.assertEqual(self.client.get(reverse("reviews:detail", args=[999])).status_code, 404)

    def test_mock_data_is_labeled(self):
        self.assertContains(self.client.get(reverse("reviews:history")), "Mock data")

    def test_upload_rejects_non_pptx_and_keeps_fields(self):
        bad = SimpleUploadedFile("deck.ppt", b"x")
        r = self.client.post(reverse("reviews:create"), {
            "title": "Keep me", "business_question": "Q?", "reviewer": "Maya Chen", "deck_file": bad})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Only .pptx files", status_code=400)
        self.assertContains(r, 'value="Keep me"', status_code=400)

    def test_upload_accepts_pptx_and_redirects_to_history(self):
        ok = SimpleUploadedFile("deck.pptx", b"PK")
        r = self.client.post(reverse("reviews:create"), {
            "title": "T", "business_question": "Q?", "reviewer": "New Person", "deck_file": ok})
        self.assertRedirects(r, reverse("reviews:history"))

    def test_feedback_requires_note(self):
        r = self.client.post(reverse("reviews:feedback", args=[1]), {"reviewer": "A", "note": "  "})
        self.assertEqual(r.status_code, 400)

    def test_output_is_escaped(self):
        r = self.client.post(reverse("reviews:feedback", args=[1]), {"reviewer": "<script>x</script>", "note": ""})
        self.assertNotContains(r, "<script>x</script>", status_code=400)
