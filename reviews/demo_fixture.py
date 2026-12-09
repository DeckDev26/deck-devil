"""Labeled offline result in the review_deck() contract shape.

It tests transport and UI only. It is NOT derived from the uploaded file and
must always be shown with its demo label (TESTS.md #6)."""
import copy

DEMO_RESULT = {
    "schema_version": "1",
    "mode": "demo_fixture",
    "findings": [
        {
            "category": "incrementality",
            "priority": "critical",
            "question": (
                "Berapa order tambahan di level platform setelah dikurangi "
                "perpindahan dari Video, sebelum subsidi digandakan?"
            ),
            "decision_impact": "Menentukan apakah Live layak di-scale atau pilot perlu direvisi.",
            "evidence_needed": (
                "Order platform, Live dan Video periode setara, plus pembanding tanpa promo."
            ),
            "anchor_kind": "not_covered",
            "slide_no": None,
            "claim_excerpt": None,
            "source_ids": [],
        },
        {
            "category": "economics",
            "priority": "high",
            "question": "Berapa kontribusi per order tambahan setelah biaya subsidi?",
            "decision_impact": "Kalau negatif, menggandakan subsidi memperbesar kerugian.",
            "evidence_needed": "Biaya subsidi per order dan margin kontribusi per order tambahan.",
            "anchor_kind": "not_covered",
            "slide_no": None,
            "claim_excerpt": None,
            "source_ids": [],
        },
        {
            "category": "risk",
            "priority": "medium",
            "question": "Kapan program dihentikan kalau order tambahan tidak tercapai?",
            "decision_impact": "Tanpa batas berhenti, risiko biaya tidak terkendali.",
            "evidence_needed": "Owner, metrik pemicu stop, dan tanggal evaluasi.",
            "anchor_kind": "not_covered",
            "slide_no": None,
            "claim_excerpt": None,
            "source_ids": [],
        },
    ],
    "topline_checks": [
        {
            "slide_no": None,
            "scope": "live",
            "metric": "avg_daily_orders",
            "month": "2026-11",
            "unit": "orders/day",
            "declared_value": "1120",
            "reference_value": "1120",
            "prior_value": "1000",
            "computed_yoy_pct": "12.0",
            "status": "match",
            "reason": "Nilai demo fixture, bukan hasil ekstraksi file ini.",
        }
    ],
    "warnings": [
        "Demo fixture: hasil tetap, tidak dibaca dari file yang di-upload.",
    ],
}


def demo_result():
    return copy.deepcopy(DEMO_RESULT)
