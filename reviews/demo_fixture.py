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
            "question": "Before doubling the subsidy: how many of these Live orders would have happened anyway on Video?",
            "decision_impact": "If most orders just moved from Video to Live, doubling the subsidy pays more for the same sales.",
            "evidence_needed": "Orders for platform, Live and Video in the same period, plus a comparison without the promo.",
            "indonesian": {
                "question": "Sebelum subsidi digandakan: berapa banyak order Live ini yang sebenarnya tetap terjadi lewat Video?",
                "decision_impact": "Kalau order cuma pindah dari Video ke Live, subsidi dua kali lipat berarti bayar lebih untuk penjualan yang sama.",
                "evidence_needed": "Order platform, Live, dan Video di periode yang sama, plus pembanding tanpa promo.",
            },
            "anchor_kind": "not_covered",
            "slide_no": None,
            "claim_excerpt": None,
            "source_ids": [],
        },
        {
            "category": "economics",
            "priority": "high",
            "question": "After the subsidy, do we still make money on each extra order?",
            "decision_impact": "If each extra order loses money, a bigger subsidy makes the loss bigger.",
            "evidence_needed": "Subsidy cost per order and profit per extra order.",
            "indonesian": {
                "question": "Setelah subsidi, apakah kita masih untung dari setiap order tambahan?",
                "decision_impact": "Kalau tiap order tambahan rugi, subsidi yang lebih besar justru memperbesar kerugian.",
                "evidence_needed": "Biaya subsidi per order dan untung per order tambahan.",
            },
            "anchor_kind": "not_covered",
            "slide_no": None,
            "claim_excerpt": None,
            "source_ids": [],
        },
        {
            "category": "risk",
            "priority": "medium",
            "question": "When do we stop the program if the extra orders do not show up?",
            "decision_impact": "Without a stop point, costs can keep growing with no result.",
            "evidence_needed": "An owner, the number that triggers a stop, and a review date.",
            "indonesian": {
                "question": "Kapan program dihentikan kalau order tambahannya tidak muncul?",
                "decision_impact": "Tanpa titik berhenti, biaya bisa terus naik tanpa hasil.",
                "evidence_needed": "Penanggung jawab, angka pemicu berhenti, dan tanggal evaluasi.",
            },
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
