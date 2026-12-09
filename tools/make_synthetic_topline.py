"""Generate a fully synthetic top line for the demo world. Nothing here is
derived from real data: levels, growth and seasonality are invented.

Writes (default folder kb-deck-devil-synthetic/topline-kb/):
  topline_adg_ado.csv  daily, same columns as the team's topline file:
                       date_id, {platform,live,video,sm}_{ado,adg}
  topline_monthly.csv  monthly averages in the app's Topline KB format:
                       month,scope,metric,value,unit (sm -> external_affiliate)

Units: ADO = orders/day, ADG = USD/day (demo world, matches the MCN sample deck).
Deterministic (fixed seed) so the demo is repeatable.
"""
import csv
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "kb-deck-devil-synthetic" / "topline-kb"
START, END = date(2025, 1, 1), date(2026, 11, 30)
rng = random.Random(20261209)

# Invented demo-world levels at START and yearly growth (orders/day, USD/order).
SERIES = {
    #          ADO at start, yearly ADO growth, AOV USD, yearly AOV drift
    "platform": (6_000_000, 0.10, 10.0, 0.01),
    "live":     (520_000,   0.30, 12.5, 0.02),
    "video":    (480_000,   0.42, 11.0, 0.03),
    "sm":       (300_000,   0.15, 13.0, 0.00),
}
DOUBLE_DATE_LIFT = {"platform": 1.9, "live": 2.6, "video": 2.1, "sm": 1.6}
RAMADAN_2025 = (date(2025, 3, 1), date(2025, 3, 30))
RAMADAN_2026 = (date(2026, 2, 18), date(2026, 3, 19))


def seasonal(day, series):
    f = 1.0
    if day.month == day.day:                              # 1.1 ... 11.11, 12.12
        f *= DOUBLE_DATE_LIFT[series]
    elif day.day >= 25 or day.day == 1:                   # payday window
        f *= 1.12
    if day.weekday() >= 5:
        f *= 1.04
    for start, end in (RAMADAN_2025, RAMADAN_2026):
        if start <= day <= end:
            f *= 1.08 if (end - day).days < 10 else 0.97  # pre-Lebaran peak
    f *= 1 + 0.03 * math.sin(2 * math.pi * day.timetuple().tm_yday / 365)
    return f


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    days = (END - START).days + 1
    daily = []
    for i in range(days):
        day = START + timedelta(days=i)
        years = i / 365.0
        row = {"date_id": day.isoformat()}
        for name, (ado0, g_ado, aov0, g_aov) in SERIES.items():
            ado = ado0 * (1 + g_ado) ** years * seasonal(day, name) * rng.uniform(0.96, 1.04)
            aov = aov0 * (1 + g_aov) ** years * rng.uniform(0.98, 1.02)
            row[f"{name}_ado"] = round(ado, 2)
            row[f"{name}_adg"] = round(ado * aov, 2)
        daily.append(row)

    cols = ["date_id"] + [f"{s}_{m}" for s in SERIES for m in ("ado", "adg")]
    with open(OUT / "topline_adg_ado.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(daily)

    scope_name = {"platform": "platform", "live": "live", "video": "video", "sm": "external_affiliate"}
    months = {}
    for row in daily:
        months.setdefault(row["date_id"][:7], []).append(row)
    with open(OUT / "topline_monthly.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "scope", "metric", "value", "unit"])
        for month, rows in sorted(months.items()):
            for s in SERIES:
                ado = sum(r[f"{s}_ado"] for r in rows) / len(rows)
                adg = sum(r[f"{s}_adg"] for r in rows) / len(rows)
                w.writerow([month, scope_name[s], "avg_daily_orders", round(ado), "orders/day"])
                w.writerow([month, scope_name[s], "avg_daily_gmv", round(adg), "USD/day"])
    print(f"days: {len(daily)} | months: {len(months)} | written to {OUT}")


if __name__ == "__main__":
    main()
