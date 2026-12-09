"""Find checkable number claims in an extract, deterministically.

Each claim keeps the slide it was read from. Anything whose scope, metric or
period is not clear on that slide becomes an unverified claim, never a guess.

Understood: ADO/orders, ADG/GMV, months like "Nov 2025", "2025-11", "Jun-26",
amounts like "1.120", "$10.81M", "643K", and YoY text like "Live ADG +33.7% YoY".
A table needs a period column (one row per period); tables with periods as
column headers are skipped on purpose (they usually hold sub-groups such as
"MCN ADG", which are not top-line numbers)."""
import re
from decimal import Decimal, InvalidOperation

MONTHS = {
    "jan": 1, "januari": 1, "january": 1,
    "feb": 2, "februari": 2, "february": 2,
    "mar": 3, "maret": 3, "march": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "juli": 7, "july": 7,
    "agu": 8, "agt": 8, "agustus": 8, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "des": 12, "desember": 12, "dec": 12, "december": 12,
}
_MONTH_ALT = "|".join(sorted(MONTHS, key=len, reverse=True))
MONTH_NAME_RE = re.compile(rf"\b({_MONTH_ALT})\.?\s+(20\d{{2}})\b", re.I)
MONTH_SHORT_RE = re.compile(rf"\b({_MONTH_ALT})\.?[\s\-']+'?(\d{{2}})\b", re.I)    # Jun-26, Jun '26
MONTH_ISO_RE = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])\b")

SCOPE_PATTERNS = [
    ("external_affiliate", re.compile(r"\b(external|affiliate|afiliasi|social media|sosmed)\b", re.I)),
    ("live", re.compile(r"\blive\b", re.I)),
    ("video", re.compile(r"\bvideo\b", re.I)),
    ("platform", re.compile(r"\b(platform|total)\b", re.I)),
]
METRIC_PATTERNS = [
    ("avg_daily_gmv", re.compile(r"\b(gmv|adg)\b", re.I)),
    ("unique_users", re.compile(r"(unique users?|pengguna unik|pembeli unik)", re.I)),
    ("avg_daily_orders", re.compile(r"\b(ado|orders?|pesanan)\b", re.I)),
]
PERCENT_RE = re.compile(r"([+\-−]?\s?\d+(?:[.,]\d+)?)\s?%")
YOY_HINT_RE = re.compile(r"(yoy|year[- ]over[- ]year|dibanding(?:kan)? (?:tahun|periode) lalu|vs\.? tahun lalu)", re.I)
DOWN_RE = re.compile(r"\b(turun|down|decline|drop|menurun)\b", re.I)
SCALES = {"k": Decimal(1_000), "rb": Decimal(1_000), "m": Decimal(1_000_000),
          "jt": Decimal(1_000_000), "b": Decimal(1_000_000_000), "bn": Decimal(1_000_000_000)}
AMOUNT_RE = re.compile(r"^\s*(?P<cur>US\$|\$|Rp|IDR)?\s*(?P<num>[+\-−]?\d[\d.,]*)\s*(?P<scale>k|rb|m|jt|bn|b)?\s*$", re.I)


def parse_number(text):
    """'1.000' / '1,120' / '1120.0' / '12,5' -> Decimal, or None."""
    raw = re.sub(r"[^\d.,\-−+]", "", str(text or "")).replace("−", "-").lstrip("+")
    if not re.search(r"\d", raw):
        return None
    if re.fullmatch(r"-?\d{1,3}([.,]\d{3})+", raw) and len(set(re.findall(r"[.,]", raw))) == 1:
        raw = re.sub(r"[.,]", "", raw)               # thousands separators only
    elif "," in raw and "." in raw:
        last = max(raw.rfind(","), raw.rfind("."))
        raw = re.sub(r"[.,]", "", raw[:last]) + "." + raw[last + 1:]
    else:
        raw = raw.replace(",", ".")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def parse_amount(text):
    """'$10.81M' -> (10810000, scale 1e6, places 2, 'USD'); '643K' -> (643000, 1e3, 0, None);
    '1.120' -> (1120, 1, 0, None). None if the cell is not a single amount."""
    match = AMOUNT_RE.match(str(text or ""))
    if not match:
        return None
    number = parse_number(match.group("num"))
    if number is None:
        return None
    scale_key = (match.group("scale") or "").lower()
    scale = SCALES.get(scale_key, Decimal(1))
    exponent = number.as_tuple().exponent
    places = -exponent if isinstance(exponent, int) and exponent < 0 else 0
    cur = (match.group("cur") or "").upper()
    currency = "USD" if "$" in cur else "IDR" if cur in ("RP", "IDR") else None
    return number * scale, scale, places, currency


def parse_month(text):
    text = str(text or "")
    iso = MONTH_ISO_RE.search(text)
    if iso:
        return f"{iso.group(1)}-{iso.group(2)}"
    named = MONTH_NAME_RE.search(text)
    if named:
        return f"{named.group(2)}-{MONTHS[named.group(1).lower()]:02d}"
    short = MONTH_SHORT_RE.search(text)
    if short:
        return f"20{short.group(2)}-{MONTHS[short.group(1).lower()]:02d}"
    return None


def find_scope(text):
    found = {scope for scope, pattern in SCOPE_PATTERNS if pattern.search(text or "")}
    return found.pop() if len(found) == 1 else None


def last_scope_before(text, end):
    """Scope word closest before position `end` (for 'Live +34% and Video +52%')."""
    best, best_pos = None, -1
    for scope, pattern in SCOPE_PATTERNS:
        for m in pattern.finditer(text[:end]):
            if m.start() > best_pos:
                best, best_pos = scope, m.start()
    return best


def find_metric(text):
    for metric, pattern in METRIC_PATTERNS:
        if pattern.search(text or ""):
            return metric
    return None


def _unit_for(metric, currency):
    if metric == "avg_daily_gmv" and currency:
        return f"{currency}/day"
    return None


def _table_claims(slide, table):
    if len(table) < 2:
        return []
    header = [h.lower() for h in table[0]]
    period_col = next((i for i, h in enumerate(header) if re.search(r"periode|period|bulan|month", h)), None)
    scope_col = next((i for i, h in enumerate(header) if re.search(r"scope|channel|kanal", h)), None)
    if period_col is None:
        period_col = next((i for i in range(len(header)) if parse_month(table[1][i])), None)
    if period_col is None:
        return []
    slide_text = f"{slide['title']}\n{slide['text']}"
    claims = []
    for col, head in enumerate(table[0]):
        if col in (period_col, scope_col):
            continue
        metric = find_metric(head) or find_metric(slide_text)
        for row in table[1:]:
            if col >= len(row):
                continue
            amount = parse_amount(row[col])
            if amount is None:
                continue
            value, scale, places, currency = amount
            scope = find_scope(row[scope_col]) if scope_col is not None else (find_scope(head) or find_scope(slide_text))
            claims.append({
                "slide_no": slide["number"], "kind": "value", "scope": scope, "metric": metric,
                "month": parse_month(row[period_col]), "declared": value, "declared_text": row[col].strip(),
                "scale": scale, "places": places, "unit": _unit_for(metric, currency), "source": "table",
            })
    return claims


def _chart_claims(slide, chart):
    claims = []
    slide_text = f"{slide['title']}\n{slide['text']}"
    for series in chart["series"]:
        label = f"{series['name']} {chart['title']}"
        scope = find_scope(label) or find_scope(slide_text)
        metric = find_metric(label) or find_metric(slide_text)
        for point in series["points"]:
            if point["value"] is None:
                continue
            value = Decimal(str(point["value"]))
            claims.append({
                "slide_no": slide["number"], "kind": "value", "scope": scope, "metric": metric,
                "month": parse_month(point["category"]), "declared": value,
                "declared_text": format(value.normalize(), "f"), "source": "chart",
            })
    return claims


def _yoy_claims(slide, value_claims):
    claims = []
    latest_month = max((c["month"] for c in value_claims if c["month"]), default=None)
    lines = [slide["title"]] + slide["text"].splitlines()
    for line in lines:
        if not YOY_HINT_RE.search(line):
            continue
        for match in PERCENT_RE.finditer(line):
            text = match.group(1).replace(" ", "")
            value = parse_number(text)
            if value is None:
                continue
            if DOWN_RE.search(line) and value > 0 and not text.startswith("+"):
                value = -value
            month = parse_month(line) or latest_month or parse_month(slide["text"])
            scope = (last_scope_before(line, match.start()) or find_scope(line)
                     or find_scope(slide["title"]) or find_scope(slide["text"]))
            claim = {
                "slide_no": slide["number"], "kind": "yoy", "scope": scope,
                "metric": find_metric(line) or find_metric(slide["title"]) or find_metric(slide["text"])
                          or next((c["metric"] for c in value_claims if c["metric"]), None),
                "month": month, "declared": value, "declared_text": match.group(0).strip(),
                "source": "text",
            }
            if month is None:
                claim["unverified_reason"] = "Klaim YoY tanpa periode yang jelas di slide."
            claims.append(claim)
    return claims


def find_claims(extract):
    """-> list of claims for topline.check_topline_claims, deduplicated."""
    claims, seen = [], set()
    for slide in extract["slides"]:
        value_claims = []
        for table in slide["tables"]:
            value_claims += _table_claims(slide, table)
        for chart in slide["charts"]:
            value_claims += _chart_claims(slide, chart)
        for claim in value_claims + _yoy_claims(slide, value_claims):
            key = (claim["slide_no"], claim["kind"], claim["scope"], claim["metric"],
                   claim["month"], claim["declared"])
            if key not in seen:
                seen.add(key)
                claims.append(claim)
    return claims
