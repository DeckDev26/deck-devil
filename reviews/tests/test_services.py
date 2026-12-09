"""Service tests (TESTS.md 1-4, 8). No network: the OpenAI client is mocked."""
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches

from reviews.services import errors
from reviews.services.claims import find_claims, parse_month, parse_number
from reviews.services.context import select_context
from reviews.services.pptx_extract import extract_pptx
from reviews.services.provider import OpenAIProvider, get_provider
from reviews.services.review import review_deck, validate_findings
from reviews.services.topline import check_topline_claims, load_topline_csv, load_topline_rows

DEMO = Path(settings.BASE_DIR) / "demo"
TABLE_DECK = DEMO / "slides" / "live-subsidy-table.pptx"
CHART_DECK = DEMO / "slides" / "live-subsidy-chart.pptx"
TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c63000100000500010d0a2db40000000049454e44ae426082")


def finding(**overrides):
    base = {"category": "incrementality", "priority": "critical",
            "question": "Berapa order tambahan di level platform?",
            "decision_impact": "Menentukan scale atau revisi.",
            "evidence_needed": "Order platform, Live dan Video periode setara.",
            "anchor_kind": "slide", "slide_no": 4, "claim_excerpt": "Perubahan YoY Live: +12%.",
            "source_ids": []}
    base.update(overrides)
    return base


class FakeProvider:
    def __init__(self, answer):
        self.answer, self.payloads = answer, []

    def generate_review(self, payload):
        self.payloads.append(payload)
        return self.answer


class DeckBuilder:
    """Synthetic decks for edge cases, written to a temp folder."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="deck-svc-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def deck(self, name, build):
        prs = Presentation()
        build(prs)
        path = self.tmp / name
        prs.save(path)
        return path

    def table_slide(self, prs, headline, rows, claim):
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        slide.shapes.title.text = headline
        table = slide.shapes.add_table(len(rows), 3, Inches(1), Inches(2), Inches(6), Inches(1.5)).table
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                table.cell(r, c).text = value
        box = slide.shapes.add_textbox(Inches(1), Inches(4), Inches(6), Inches(1))
        box.text_frame.text = claim


class ExtractTests(DeckBuilder, SimpleTestCase):
    def test_table_deck(self):
        extract = extract_pptx(TABLE_DECK)
        slide = extract["slides"][3]
        self.assertEqual(slide["number"], 4)
        self.assertEqual(slide["title"], "Order harian Live naik 12% YoY")
        self.assertEqual(slide["tables"][0][2], ["November 2026", "Live", "1.120"])
        self.assertEqual(extract["warnings"], [])

    def test_native_chart_deck(self):
        chart = extract_pptx(CHART_DECK)["slides"][3]["charts"][0]
        points = chart["series"][0]["points"]
        self.assertEqual([p["category"] for p in points], ["Nov 2025", "Nov 2026"])
        self.assertEqual([p["value"] for p in points], [1000.0, 1120.0])

    def test_blank_deck_is_not_an_error(self):
        path = self.deck("blank.pptx", lambda prs: prs.slides.add_slide(prs.slide_layouts[6]))
        extract = extract_pptx(path)
        self.assertEqual(len(extract["slides"]), 1)
        self.assertEqual(extract["slides"][0]["text"], "")

    def test_corrupt_file(self):
        path = self.tmp / "corrupt.pptx"
        path.write_bytes(b"not a zip")
        with self.assertRaises(errors.InvalidDeckError):
            extract_pptx(path)

    def test_picture_and_unsupported_chart_warn(self):
        png = self.tmp / "x.png"
        png.write_bytes(TINY_PNG)

        def build(prs):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            slide.shapes.add_picture(str(png), Inches(1), Inches(1))
            data = CategoryChartData()
            data.categories = ["Live", "Video"]
            data.add_series("Share", (0.6, 0.4))
            slide.shapes.add_chart(XL_CHART_TYPE.PIE, Inches(1), Inches(3), Inches(4), Inches(3), data)

        warnings = extract_pptx(self.deck("pic.pptx", build))["warnings"]
        self.assertTrue(any("gambar" in w for w in warnings))
        self.assertTrue(any("belum didukung" in w for w in warnings))


class ParseTests(SimpleTestCase):
    def test_numbers(self):
        for text, expected in (("1.000", "1000"), ("1,120", "1120"), ("1120.0", "1120.0"),
                               ("+12%", "12"), ("12,5%", "12.5"), ("−3%", "-3"), ("1.234.567", "1234567")):
            with self.subTest(text=text):
                self.assertEqual(parse_number(text), Decimal(expected))

    def test_months(self):
        self.assertEqual(parse_month("November 2025"), "2025-11")
        self.assertEqual(parse_month("Des 2026"), "2026-12")
        self.assertEqual(parse_month("2026-03"), "2026-03")
        self.assertIsNone(parse_month("Q4"))


class ToplineTests(DeckBuilder, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.rows = load_topline_csv(DEMO / "topline.csv")

    def checks_for(self, path, rows=None):
        return check_topline_claims(find_claims(extract_pptx(path)), rows or self.rows)

    def assert_happy_path(self, checks):
        by_kind = {(c["month"], c["declared_value"]): c for c in checks}
        self.assertTrue(all(c["status"] == "match" for c in checks), checks)
        yoy = [c for c in checks if c["declared_value"].endswith("%")][0]
        self.assertEqual((yoy["slide_no"], yoy["scope"], yoy["metric"], yoy["month"]),
                         (4, "live", "avg_daily_orders", "2026-11"))
        self.assertEqual((yoy["reference_value"], yoy["prior_value"], yoy["computed_yoy_pct"]),
                         ("1120", "1000", "12.0"))
        self.assertEqual(len(by_kind), 3)

    def test_table_deck_verifies_plus_12(self):
        self.assert_happy_path(self.checks_for(TABLE_DECK))

    def test_native_chart_deck_verifies_plus_12(self):
        self.assert_happy_path(self.checks_for(CHART_DECK))

    def test_mismatch_plus_22(self):
        path = self.deck("mismatch.pptx", lambda prs: self.table_slide(
            prs, "Order harian Live naik 22% YoY",
            [["Periode", "Scope", "Rata-rata order harian"], ["November 2025", "Live", "1.000"],
             ["November 2026", "Live", "1.120"]], "Perubahan YoY Live: +22%."))
        yoy = [c for c in self.checks_for(path) if c["declared_value"].endswith("%")][0]
        self.assertEqual((yoy["status"], yoy["declared_value"], yoy["computed_yoy_pct"]),
                         ("mismatch", "22%", "12.0"))

    def test_missing_live_rows_is_unverified(self):
        platform_only = load_topline_rows([
            {"month": m, "scope": "platform", "metric": "avg_daily_orders", "value": "9000", "unit": "orders/day"}
            for m in ("2025-11", "2026-11")])
        checks = self.checks_for(TABLE_DECK, platform_only)
        self.assertTrue(all(c["status"] == "unverified" for c in checks))
        self.assertTrue(all(c["reference_value"] is None for c in checks))

    def test_prior_zero_gives_no_yoy(self):
        rows = load_topline_rows([
            {"month": "2025-11", "scope": "live", "metric": "avg_daily_orders", "value": "0", "unit": "orders/day"},
            {"month": "2026-11", "scope": "live", "metric": "avg_daily_orders", "value": "1120", "unit": "orders/day"}])
        yoy = [c for c in self.checks_for(TABLE_DECK, rows) if c["declared_value"].endswith("%")][0]
        self.assertEqual((yoy["status"], yoy["computed_yoy_pct"]), ("unverified", None))

    def test_bad_reference_data(self):
        row = {"month": "2026-11", "scope": "live", "metric": "avg_daily_orders", "value": "1", "unit": "orders/day"}
        for bad in ([row, row], [{**row, "value": "x"}], [{**row, "scope": "tv"}]):
            with self.subTest(bad=bad), self.assertRaises(errors.ToplineDataError):
                load_topline_rows(bad)


class ContextTests(SimpleTestCase):
    def test_bounds_and_relevance(self):
        notes = [{"id": f"note-{i}", "text": "x" * 5000} for i in range(12)]
        sources = [
            {"id": "competitor-tiktok-kb/live", "library": "competitor", "title": "Live subsidy",
             "text": "## Live specials\nLive voucher subsidy rules.\n\n## Fees\nUnrelated fee table."},
            {"id": "competitor-tiktok-kb/grocery", "library": "competitor", "title": "Grocery",
             "text": "## Warehouses\nCold chain logistics only."},
            {"id": "content-creator-kb/05_review_checklist", "library": "content", "title": "Checklist",
             "text": "## Checks\nBaseline and cannibalisation."},
        ]
        ctx = select_context(business_question="Should we scale the Live subsidy?",
                             slides=[{"title": "Live", "text": "voucher Live", "tables": []}],
                             reviewer_notes=notes, public_sources=sources)
        self.assertEqual(len(ctx["reviewer_notes"]), 8)
        self.assertEqual(len(ctx["reviewer_notes"][0]["text"]), 1200)
        ids = [s["id"] for s in ctx["public_sources"]]
        self.assertEqual(ids, ["content-creator-kb/05_review_checklist", "competitor-tiktok-kb/live"])
        self.assertEqual(ctx["public_sources"][0]["kind"], "guide")
        self.assertIn("Live voucher", ctx["public_sources"][1]["text"])

    def test_long_docs_are_trimmed_to_best_sections(self):
        body = "\n\n".join(f"## Section {i}\n" + ("filler " * 200) for i in range(6))
        body += "\n\n## MCN growth\nMCN creators cohort growth baseline."
        ctx = select_context(business_question="MCN creators growth", slides=[],
                             reviewer_notes=[], public_sources=[
                                 {"id": "content-creator-kb/02", "library": "content", "title": "MCN", "text": body}])
        text = ctx["public_sources"][0]["text"]
        self.assertIn("MCN growth", text)
        self.assertLessEqual(len(text), 2502)


class ReviewTests(DeckBuilder, SimpleTestCase):
    def run_review(self, answer, path=TABLE_DECK, notes=None, sources=None):
        provider = FakeProvider(answer)
        result = review_deck(pptx_path=path, business_question="Should we scale the Live campaign?",
                             reviewer_notes=notes or [], public_sources=sources or [],
                             topline_rows=load_topline_csv(DEMO / "topline.csv"), provider=provider)
        return result, provider

    def test_happy_path_result_shape(self):
        result, provider = self.run_review({"findings": [finding(), finding(
            anchor_kind="not_covered", slide_no=7, claim_excerpt="x", question="Biaya per order?",
            category="economics", priority="high")]})
        self.assertEqual((result["schema_version"], result["mode"]), ("1", "live"))
        self.assertEqual(len(result["findings"]), 2)
        self.assertEqual(result["findings"][1]["slide_no"], None)  # not_covered clears anchor
        self.assertTrue(all(c["status"] == "match" for c in result["topline_checks"]))
        payload = provider.payloads[0]
        self.assertEqual(payload["slides"][3]["slide_no"], 4)
        self.assertIn("topline_checks", payload)

    def test_notes_and_sources_are_passed_and_ids_checked(self):
        notes = [{"id": "note-feedback-1", "text": "Ask about channel shift from Video to Live"}]
        result, provider = self.run_review({"findings": [finding(source_ids=["note-feedback-1"])]}, notes=notes)
        self.assertEqual(result["findings"][0]["source_ids"], ["note-feedback-1"])
        self.assertEqual(provider.payloads[0]["reviewer_notes"][0]["id"], "note-feedback-1")
        with self.assertRaises(errors.InvalidProviderResponse):
            self.run_review({"findings": [finding(source_ids=["made-up"])]}, notes=notes)

    def test_rejects_invented_slide_and_bad_schema(self):
        for bad in ({"findings": [finding(slide_no=99)]}, {"findings": []},
                    {"findings": [finding()] * 11}, {"findings": [finding(priority="low")]},
                    {"findings": [finding(question=" ")]}, {"nope": 1}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(errors.InvalidProviderResponse):
                self.run_review(bad)

    def test_duplicate_questions_dropped(self):
        result, _ = self.run_review({"findings": [finding(), finding()]})
        self.assertEqual(len(result["findings"]), 1)

    def test_blank_deck_warns(self):
        path = self.deck("blank.pptx", lambda prs: prs.slides.add_slide(prs.slide_layouts[6]))
        result, _ = self.run_review({"findings": [finding(anchor_kind="not_covered", slide_no=None,
                                                          category="decision")]}, path=path)
        self.assertTrue(any("tidak berisi" in w for w in result["warnings"]))
        self.assertEqual(result["topline_checks"], [])

    def test_corrupt_deck_raises_before_provider(self):
        path = self.tmp / "bad.pptx"
        path.write_bytes(b"nope")
        provider = FakeProvider({"findings": [finding()]})
        with self.assertRaises(errors.InvalidDeckError):
            review_deck(pptx_path=path, business_question="q", reviewer_notes=[], public_sources=[],
                        topline_rows=[], provider=provider)
        self.assertEqual(provider.payloads, [])


class ProviderTests(SimpleTestCase):
    def fake_client(self, content='{"findings": []}', finish="stop", refusal=None, raises=None):
        message = SimpleNamespace(content=content, refusal=refusal)
        response = SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish)])
        create = mock.Mock(side_effect=raises) if raises else mock.Mock(return_value=response)
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), create

    def test_request_uses_strict_schema_and_model(self):
        client, create = self.fake_client()
        provider = OpenAIProvider(api_key="unused", model="test-model", timeout=5, client=client)
        self.assertEqual(provider.generate_review({"business_question": "q"}), {"findings": []})
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["model"], "test-model")
        self.assertEqual(kwargs["response_format"]["json_schema"]["strict"], True)
        self.assertEqual(kwargs["messages"][0]["role"], "system")
        self.assertEqual(kwargs["timeout"], 5)

    def test_failures_map_to_service_errors(self):
        import openai

        cases = [
            (dict(raises=openai.APITimeoutError(request=mock.Mock(headers={}))), errors.ProviderFailed),
            (dict(refusal="no"), errors.ProviderFailed),
            (dict(finish="length"), errors.InvalidProviderResponse),
            (dict(content="not json"), errors.InvalidProviderResponse),
        ]
        for kwargs, exc in cases:
            client, _ = self.fake_client(**kwargs)
            with self.subTest(kwargs=list(kwargs)), self.assertRaises(exc):
                OpenAIProvider(api_key="unused", model="m", client=client).generate_review({})

    def test_unconfigured_provider(self):
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "", "OPENAI_MODEL": ""}):
            with self.assertRaises(errors.ProviderUnavailable):
                get_provider()


class ValidateTests(SimpleTestCase):
    def test_slide_bool_is_not_an_int(self):
        with self.assertRaises(errors.InvalidProviderResponse):
            validate_findings({"findings": [finding(slide_no=True)]},
                              slides=[{"number": 1, "title": "", "text": ""}], allowed_source_ids=set())


class AlignTests(DeckBuilder, SimpleTestCase):
    """Top-line align for decks that use ADO/ADG, Mon-YY months and $M / K amounts."""

    def rows(self):
        return load_topline_rows([
            {"month": m, "scope": s, "metric": met, "value": v, "unit": u}
            for m, s, met, v, u in (
                ("2025-06", "live", "avg_daily_gmv", "8085406", "USD/day"),
                ("2026-06", "live", "avg_daily_gmv", "10806466", "USD/day"),
                ("2025-06", "video", "avg_daily_gmv", "6771157", "USD/day"),
                ("2026-06", "video", "avg_daily_gmv", "9943151", "USD/day"),
                ("2025-06", "live", "avg_daily_orders", "643275", "orders/day"),
                ("2026-06", "live", "avg_daily_orders", "840020", "orders/day"),
            )])

    def test_parsers(self):
        from reviews.services.claims import parse_amount
        self.assertEqual(parse_month("Jun-26"), "2026-06")
        self.assertEqual(parse_month("Jun '25"), "2025-06")
        value, scale, places, currency = parse_amount("$10.81M")
        self.assertEqual((value, scale, places, currency), (Decimal("10810000"), Decimal(1_000_000), 2, "USD"))
        self.assertEqual(parse_amount("643K")[0], Decimal("643000"))
        self.assertIsNone(parse_amount("12.4% of creators"))

    def test_context_slide_aligns_and_flags_wrong_yoy(self):
        path = self.deck("mcn.pptx", lambda prs: self.table_slide(
            prs, "Content top line | Live and Video outgrew the platform.",
            [["Period", "Scope", "ADG"], ["Jun-25", "Live", "$8.09M"], ["Jun-26", "Live", "$10.81M"]],
            "Live ADG grew +33.7% YoY and Video ADG grew +52% YoY in June 2026."))
        checks = check_topline_claims(find_claims(extract_pptx(path)), self.rows())
        by = {(c["scope"], c["declared_value"]): c for c in checks}
        self.assertEqual(by[("live", "$10.81M")]["status"], "match")
        self.assertEqual(by[("live", "+33.7%")]["status"], "match")
        video = by[("video", "+52%")]
        self.assertEqual((video["status"], video["computed_yoy_pct"]), ("mismatch", "46.8"))

    def test_wrong_rounded_amount_is_mismatch(self):
        path = self.deck("bad.pptx", lambda prs: self.table_slide(
            prs, "Live", [["Period", "Scope", "ADG"], ["Jun-26", "Live", "$10.95M"]], "No YoY here."))
        checks = check_topline_claims(find_claims(extract_pptx(path)), self.rows())
        self.assertEqual(checks[0]["status"], "mismatch")

    def test_subgroup_tables_with_months_as_columns_are_ignored(self):
        path = self.deck("sub.pptx", lambda prs: self.table_slide(
            prs, "MCN business", [["Live and Video", "Jan-26", "Feb-26"], ["MCN ADG", "$1.62M", "$1.98M"]],
            "MCNs hold 12% of Creator ADG."))
        self.assertEqual(find_claims(extract_pptx(path)), [])
