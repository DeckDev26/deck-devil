<div align="center">

<img src="branding/deckdevil-social-preview-1280x640.png" alt="DeckDevil — Let the devil take your deck to the next level" width="100%"/>

<br/>

**The devil's advocate your reporting deck meets _before_ your manager does.**

Upload a PowerPoint, state the business question, pick your reviewer.
DeckDevil checks your numbers against the top line and asks the questions
that could change the decision.

<br/>

<a href="https://deck-devil-production.up.railway.app/"><img src="https://img.shields.io/badge/%F0%9F%98%88%20Try%20the%20live%20demo-deck--devil--production.up.railway.app-FF3B5C?style=for-the-badge" alt="Try the live demo"/></a>

**🔗 Live demo: https://deck-devil-production.up.railway.app/**

<br/>

![Python](https://img.shields.io/badge/Python-3.10%2B-8B1A2B?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-8B1A2B?style=for-the-badge&logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-local-8B1A2B?style=for-the-badge&logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-114%20passing-FF3B5C?style=for-the-badge)
![Data](https://img.shields.io/badge/data-100%25%20synthetic-FF3B5C?style=for-the-badge)

[Why](#-why-deckdevil) · [Features](#-what-it-does) · [How it works](#%EF%B8%8F-how-it-works) · [Quick start](#-quick-start) · [Demo](#-the-90-second-demo) · [Architecture](#%EF%B8%8F-architecture) · [Status](#%EF%B8%8F-status)

</div>

---

## 🔥 Why DeckDevil?

Analysts revise the same reporting deck again and again before a manager can make a call.
Not because the slides are ugly, but because the first draft reports **what happened** without showing
**what decision the evidence supports**.

DeckDevil reviews the **logic and the evidence**, not the fonts.

<table>
<tr>
<td width="50%" valign="top">

### 😇 Your deck says
> *"Live average daily orders are up **+12% YoY**.
> Double the subsidy budget."*

</td>
<td width="50%" valign="top">

### 😈 DeckDevil asks
> ✅ **Number check:** the figure matches the top line, and the YoY is recomputed in code.
>
> 🔴 **Critical (incrementality):** would doubling the subsidy *add* platform orders,
> or just move buyers from Video to Live? What evidence shows net new demand?

</td>
</tr>
</table>

A matching number verifies the claim. It does **not** prove the causality, so that's the next question DeckDevil asks.

---

## ✨ What it does

| | Feature | What you get |
|---|---|---|
| 📥 | **Upload in one step** | One `.pptx` (max 15 MB, 30 slides), a business question and a searchable reviewer picker with inline "add reviewer". The deck title is pre-filled from the file name, and a progress overlay shows the review running. |
| 🔍 | **Extraction** | Slide text, native tables and native PowerPoint charts (bar/line), read from the file only. No macros (`.pptm` is rejected) and no external links. Pictures and unsupported charts produce a warning. |
| 🧮 | **Number check** | Scope · metric · month · unit matched against the Topline KB. YoY is computed in code with decimal math; model arithmetic is never trusted. |
| 🎯 | **Feedback questions** | 1–10 findings, strongest first, each with *priority*, *decision impact*, *evidence needed* and a slide anchor (or "Belum dibahas" for gaps). No filler. |
| 🖼️ | **Slide screenshots** | Optional slide previews on the deck page, rendered locally with LibreOffice. |
| 🚩 | **Flag a bad question** | Mark an AI question as off-topic, wrong, already answered or too vague. The flag becomes a note in that reviewer's KB, so the next review avoids it. |
| 📝 | **Presentation records** | After the meeting, save what the reviewer actually said, with the date and session type. Notes are versioned into **that reviewer's KB only** and never reach another reviewer. |
| 📚 | **Versioned Knowledge Bases** | Five default KBs ship with the app: Macro, Shopee, Content & Creator, Competitor (TikTok Shop) and Topline numbers. Every edit creates a new version, and old versions can be restored. |
| 🛟 | **Fails safely** | Corrupt files, timeouts and invalid model output give a clear error and a one-click **Retry** on the same record. |

---

## ⚙️ How it works

```mermaid
flowchart LR
    A["📄 Upload .pptx<br/>+ business question<br/>+ reviewer"] --> B["🔍 Extract<br/>text · tables · native charts"]
    B --> C["🧮 Number check<br/>scope · metric · period · YoY"]
    C --> D["📚 Context<br/>reviewer KB first,<br/>then default KBs"]
    D --> E["😈 Director Rubric<br/>AI review"]
    E --> F["✅ Validate<br/>schema · slide IDs · source IDs"]
    F --> G["🗂️ Deck page<br/>checks · questions · slides"]
    G -- "📝 Presentation record<br/>🚩 Flag" --> D
```

**The order matters.** Deterministic checks run *before* the AI sees anything. Every model output is
treated as an untrusted candidate: slide numbers and source IDs that aren't in the input are rejected, never shown.

### Every number check has an explicit status

| status | meaning |
|---|---|
| 🟢 `match` | The declared value agrees with the reference at the displayed precision (`+12%` ≙ `12.0%`). |
| 🔴 `mismatch` | e.g. declared `+22%`, computed `+12%`. Fix the slide before the meeting. |
| ⚪ `unverified` | Missing scope, ambiguous period, image-only number or a zero prior. **Never guessed.** |

---

## 🚀 Quick start

> Windows + PowerShell, Python 3.10 or newer.

```powershell
git clone https://github.com/DeckDev26/deck-devil.git
```

```powershell
cd deck-devil
```

```powershell
py -m venv .venv
```

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
& .\.venv\Scripts\python.exe manage.py migrate
```

```powershell
& .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Then open **http://127.0.0.1:8000/** 🎉 `migrate` also loads the five default KBs, so a fresh clone is ready to review.

<details>
<summary><b>🧪 Run the checks</b></summary>

```powershell
& .\.venv\Scripts\python.exe manage.py check
```

```powershell
& .\.venv\Scripts\python.exe manage.py test
```

</details>

<details>
<summary><b>🔑 Live AI mode (optional)</b></summary>

Without configuration, DeckDevil runs on a clearly labeled **demo fixture**, so no key is needed.
For the real pipeline, copy `.env.example` to `.env` (git-ignored) and set:

| Variable | Purpose |
|---|---|
| `DECK_REVIEW_MODE` | `demo_fixture` (labeled fixed result) or `service` (real extraction + checks + AI) |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | Your key and the exact API model ID your account may use |
| `OPENAI_TIMEOUT_SECONDS` | Provider timeout, default `60` |
| `SLIDE_PREVIEWS` / `SOFFICE_PATH` | Slide screenshots via LibreOffice (`0` turns them off) |

Keys stay in `.env` and never go into Git, logs or chat.

</details>

<details>
<summary><b>🧰 Rebuild the KB and demo deck</b></summary>

```powershell
& .\.venv\Scripts\python.exe tools\build_public_kb.py
```

```powershell
& .\.venv\Scripts\python.exe tools\make_synthetic_topline.py
```

```powershell
& .\.venv\Scripts\python.exe tools\make_demo_deck.py "<source.pptx>" "<output.pptx>"
```

`make_demo_deck.py` adds a top-line slide built from the synthetic Topline KB, with one deliberately wrong YoY claim to show a mismatch.

</details>

---

## 🎬 The 90-second demo

1. **Upload** a demo deck with the question *"Should we scale the Live campaign?"*
2. **Number check:** matching figures turn 🟢, and the planted wrong YoY turns 🔴 `mismatch`.
3. **Open the top question:** *"Would scale add orders or shift channels?"*
4. **Save a presentation record** from the meeting: *"Ask whether Live gained at Video's expense."*
5. **Upload a second deck** for the same reviewer. The note now shapes the review, without ever being
   attributed to the AI, and it never reaches a different reviewer.

> 💡 The in-app Topline KB uses its own synthetic "demo world" (USD, ADO/ADG per day and per month).
> The older `demo/slides/live-subsidy-*.pptx` decks (Live 1,000 → 1,120) match `demo/topline.csv`,
> which the automated tests use, so they will show a mismatch against the in-app KB.

---

## 🏗️ Architecture

```
deck-devil/
├── config/                       # Django settings + root URLs
├── reviews/
│   ├── models.py                 # Reviewer · Deck · ReviewerFeedback · KnowledgeBase(+Version) · QuestionFlag
│   ├── services/
│   │   ├── pptx_extract.py       # text, tables, native charts → warnings for the rest
│   │   ├── claims.py             # numeric claims located in the extract
│   │   ├── topline.py            # CSV validation + deterministic YoY checks
│   │   ├── context.py            # reviewer KB first, then default KBs
│   │   ├── prompts.py            # Director Rubric prompt
│   │   ├── provider.py           # OpenAI provider with timeout + strict schema
│   │   └── review.py             # orchestrates everything → validated result
│   ├── kb.py · kb_loader.py      # KB versioning and default-KB seeding
│   ├── slide_render.py           # optional LibreOffice slide screenshots
│   ├── templates/reviews/        # Home · Deck files · Deck page · KB · Reviewers · Help
│   ├── static/reviews/           # CSS, JS, mascot and KB illustrations
│   └── tests/                    # 114 tests
├── kb-deck-devil-synthetic/      # the only KB the app and AI may read (public or synthetic)
├── tools/                        # KB, topline and demo-deck builders
├── demo/                         # synthetic test decks + topline.csv for the test suite
├── branding/                     # avatar and social preview
└── handbook/                     # product, contracts, design, tests, rubric
```

**Stack:** Django 5.2 · Django templates · minimal JS · SQLite · `python-pptx` · OpenAI SDK.

<details>
<summary><b>📐 Result contract (schema v1)</b></summary>

```jsonc
{
  "schema_version": "1",
  "mode": "live | demo_fixture",
  "findings": [{
    "category": "decision | incrementality | economics | topline | risk | external",
    "priority": "critical | high | medium",
    "question": "...",
    "decision_impact": "...",
    "evidence_needed": "...",
    "anchor_kind": "slide | not_covered",
    "slide_no": 4,
    "claim_excerpt": "...",
    "source_ids": ["..."]
  }],
  "topline_checks": [ /* slide_no, scope, metric, month, unit, declared/reference/prior values, computed_yoy_pct, status, reason */ ],
  "warnings": []
}
```

Full spec in [`handbook/CONTRACTS.md`](handbook/CONTRACTS.md).

</details>

---

## 🛡️ Trust & safety by design

- 🔒 **Synthetic only.** Every deck, number and reviewer note in this repo is fictional or from public sources. None of it is Shopee internal data or policy. The internal master KB folder is git-ignored and never read by the app.
- 🧾 **No invented evidence.** Unknown slide numbers, source IDs or values are rejected or marked *unverified*.
- 🧱 **Uploads are data, not instructions.** Slide text and sources are never executed, followed or fetched.
- 👥 **Scoped memory.** Reviewer notes and flags are filtered server-side; one reviewer's preferences never reach another's review.
- 🏷️ **Honest labels.** Demo-fixture output is always marked as such, never passed off as live AI.
- 🔑 **Secrets stay server-side.** `.env`, the local DB and uploads are git-ignored.

---

## 🗺️ Status

DeckDevil is a **one-day hackathon prototype** (9 December 2026).

- [x] Upload with validation, reviewer picker and processing progress
- [x] PPTX extraction: text, native tables, native bar/line charts
- [x] Deterministic number check: match · mismatch · unverified
- [x] AI review with strict schema, ID validation and a labeled demo fixture
- [x] Presentation records and question flags feeding the reviewer's KB
- [x] Five versioned default KBs, seeded on `migrate`
- [x] Slide screenshots (needs LibreOffice)
- [x] Same-row Retry on failure · 114 automated tests passing
- [ ] Notion-style side drawer (the deck currently opens as its own page)
- [ ] *Stretch:* generic Deck Builder outline download

**Out of scope for v1:** chart OCR, reading numbers from images, arbitrary URL retrieval, scraping, SSO, public hosting.

---

## 👥 Team

| Who | Owns |
|---|---|
| **Charles** | UI design, Upload and Deck files screens |
| **Faris** | Models, extraction, number checks, KB, AI review, backend wiring |
| **Fayyed** | Quality Assurance, Use case PPT, Shopee Content & Macroeconomy KB |
| **Kevin** | Shopee Overall & Competitor KB |

New here? Start with [`MULAI-DI-SINI.md`](MULAI-DI-SINI.md), then [`AGENTS.md`](AGENTS.md) and the [`handbook/`](handbook/).

---

<div align="center">

<img src="branding/deckdevil-avatar-500.png" alt="DeckDevil mascot" width="96"/>

**😈 Be harder on your deck than your manager will be.**

<sub>Built in one day at the BI Hackathon · All data synthetic · Not an official Shopee product</sub>

</div>
