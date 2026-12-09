"""Reference top line and deterministic claim checks (CONTRACTS.md "Top line").

Decimal math only; the model never does arithmetic. Missing, ambiguous or
zero-prior data gives "unverified", never a guess."""
import csv
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .errors import ToplineDataError

COLUMNS = ("month", "scope", "metric", "value", "unit")
SCOPES = {"platform", "live", "video", "external_affiliate"}
METRICS = {"avg_daily_orders", "avg_daily_gmv", "unique_users"}
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def load_topline_csv(csv_path):
    with open(csv_path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ToplineDataError("CSV columns must be month,scope,metric,value,unit")
        return load_topline_rows(list(reader))


def load_topline_rows(rows):
    """List of dicts -> {(month, scope, metric): {"value": Decimal, "unit": str}}."""
    keyed, units = {}, {}
    for i, row in enumerate(rows, start=1):
        month = str(row.get("month", "")).strip()
        scope = str(row.get("scope", "")).strip()
        metric = str(row.get("metric", "")).strip()
        unit = str(row.get("unit", "")).strip()
        if not MONTH_RE.match(month):
            raise ToplineDataError(f"Row {i}: bad month")
        if scope not in SCOPES or metric not in METRICS or not unit:
            raise ToplineDataError(f"Row {i}: unknown scope/metric or empty unit")
        try:
            value = Decimal(str(row.get("value", "")).strip())
        except InvalidOperation:
            raise ToplineDataError(f"Row {i}: value is not numeric")
        if not value.is_finite():
            raise ToplineDataError(f"Row {i}: value is not numeric")
        key = (month, scope, metric)
        if key in keyed:
            raise ToplineDataError(f"Row {i}: duplicate {month} {scope} {metric}")
        if units.setdefault(metric, unit) != unit:
            raise ToplineDataError(f"Row {i}: unit mismatch for {metric}")
        keyed[key] = {"value": value, "unit": unit}
    return keyed


def prior_year_month(month):
    year, mon = month.split("-")
    return f"{int(year) - 1:04d}-{mon}"


def _places(text):
    """Decimal places as displayed: '12%' -> 0, '12.5%' -> 1, '1.120' -> 0 (thousands)."""
    match = re.search(r"[.,](\d+)\s*%?\s*$", text or "")
    if not match or len(match.group(1)) == 3 and "%" not in (text or ""):
        return 0
    return len(match.group(1))


def _round(value, places):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _fmt(value):
    if value is None:
        return None
    normalized = value.normalize()
    return format(normalized, "f") if normalized == normalized.to_integral() else str(value)


def _check(claim, **fields):
    base = {
        "slide_no": claim.get("slide_no"),
        "scope": claim.get("scope"),
        "metric": claim.get("metric"),
        "month": claim.get("month"),
        "unit": None,
        "declared_value": claim.get("declared_text"),
        "reference_value": None,
        "prior_value": None,
        "computed_yoy_pct": None,
        "status": "unverified",
        "reason": "",
    }
    base.update(fields)
    return base


def check_topline_claims(claims, topline_rows):
    """claims: [{slide_no, kind: value|yoy, scope, metric, month, declared (Decimal),
    declared_text, unit?}] -> checks (CONTRACTS.md). No mutation, no external calls."""
    checks = []
    for claim in claims:
        scope, metric, month = claim.get("scope"), claim.get("metric"), claim.get("month")
        if claim.get("unverified_reason"):
            checks.append(_check(claim, reason=claim["unverified_reason"]))
            continue
        if not (scope and metric and month):
            checks.append(_check(claim, reason="Scope, metrik atau periode tidak jelas di slide."))
            continue
        current = topline_rows.get((month, scope, metric))
        if current is None:
            checks.append(_check(claim, reason=f"Tidak ada data pembanding {scope} {metric} {month}."))
            continue
        unit = current["unit"]
        prior = topline_rows.get((prior_year_month(month), scope, metric))
        yoy = None
        if prior is not None and prior["value"] != 0:
            yoy = (current["value"] - prior["value"]) / prior["value"] * 100
        fields = {
            "unit": unit,
            "reference_value": _fmt(current["value"]),
            "prior_value": _fmt(prior["value"]) if prior else None,
            "computed_yoy_pct": str(_round(yoy, 1)) if yoy is not None else None,
        }
        if claim.get("unit") and claim["unit"] != unit:
            checks.append(_check(claim, **fields, reason=f"Unit slide ({claim['unit']}) beda dengan data ({unit})."))
            continue

        declared = claim["declared"]
        places = claim.get("places", _places(claim.get("declared_text", "")))
        scale = claim.get("scale") or Decimal(1)
        if claim["kind"] == "yoy":
            if yoy is None:
                reason = ("Tidak ada data tahun lalu." if prior is None
                          else "Nilai tahun lalu nol; YoY tidak dihitung.")
                checks.append(_check(claim, **fields, reason=reason))
                continue
            ok = _round(yoy, places) == _round(declared, places)
            reason = (f"YoY dihitung {_round(yoy, 1)}% dari {fields['prior_value']} → "
                      f"{fields['reference_value']}.")
        else:
            # Compare at the precision shown on the slide, e.g. "$10.81M" -> 2 places of millions.
            ok = _round(current["value"] / scale, places) == _round(declared / scale, places)
            reason = f"Data {month}: {fields['reference_value']} {unit}."
            if yoy is None:
                reason += " YoY tidak dihitung (data tahun lalu tidak ada atau nol)."
        status = "match" if ok else "mismatch"
        if not ok:
            reason = "Angka di slide tidak sama. " + reason
        checks.append(_check(claim, **fields, status=status, reason=reason))
    return checks
