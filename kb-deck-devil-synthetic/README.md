# Deck Devil KB — safe demo set

This folder is the only KB the app and the AI may use. It contains no internal or real company data.

| Folder | What it is | How it was made |
|---|---|---|
| `macro-kb/` | Indonesia macro context | Copied from public sources (BPS, BI, news), names removed — `tools/build_public_kb.py` |
| `shopee-kb/` | Shopee seller fees, programs, policies | Copied from the public Shopee Seller Education Hub, names removed — `tools/build_public_kb.py` |
| `competitor-tiktok-kb/` | TikTok Shop seller fees, programs, policies | Copied from the public Tokopedia & TikTok Shop Academy, names removed; xlsx attachments not copied — `tools/build_public_kb.py` |
| `content-creator-kb/` | Live, Video, creators, MCNs, metrics, checklist | **Written from scratch** for the demo: generic concepts plus invented "demo world" rules. Replaces the internal content KB |
| `topline-kb/` | ADO and ADG per day and per month | **Generated from scratch** by `tools/make_synthetic_topline.py` (invented levels, growth and seasonality, USD) |

The team's master folder `kb-deck-devil/` holds internal data. It is git-ignored and must never be committed, uploaded to the app or sent to an AI provider.

Rebuild:
```powershell
.\.venv\Scripts\python.exe tools\build_public_kb.py
.\.venv\Scripts\python.exe tools\make_synthetic_topline.py
```
