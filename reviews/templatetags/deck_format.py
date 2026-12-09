"""Small display helpers for templates."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def readable(value):
    """'9943151' -> '9,943,151'; '46.8' stays; non-numbers pass through."""
    if value in (None, ""):
        return value
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return value
    if number == number.to_integral():
        return f"{int(number):,}"
    return f"{number:,}"


LABELS = {
    # value: (Bahasa Indonesia, English)
    "decision": ("Keputusannya apa?", "What is the decision?"),
    "incrementality": ("Benar-benar nambah?", "Real extra growth?"),
    "economics": ("Untung atau rugi?", "Does it pay off?"),
    "topline": ("Angkanya cocok?", "Do the numbers add up?"),
    "risk": ("Risiko & kapan berhenti", "Risks & when to stop"),
    "external": ("Konteks luar", "Outside context"),
    "critical": ("Wajib dijawab", "Must answer"),
    "high": ("Penting", "Important"),
    "medium": ("Baik dijawab", "Good to answer"),
}


@register.filter
def friendly(value, lang="id"):
    """Plain label for a category/priority value: {{ f.category|friendly:"en" }}."""
    pair = LABELS.get(value)
    if not pair:
        return value
    return pair[1] if lang == "en" else pair[0]
