# Runbook — December 9, 2026 (WIB)
## Where files go
    deck-review/
      AGENTS.md          # root entry point, commit it
      manage.py
      requirements.txt   # one shared list, generated from a fresh venv
      config/            # Django settings + root urls
      reviews/
        models.py        # Reviewer, Deck, ReviewerFeedback
        migrations/
        forms.py
        urls.py
        views.py
        services/        # pptx_extract.py, topline.py, context.py, review.py, provider.py
        templates/reviews/
        static/reviews/
        tests/           # one package; remove default tests.py if creating this package
      handbook/
        PRODUCT.md
        CONTRACTS.md
        TESTS.md
        DIRECTOR_RUBRIC.md
        BUILD.md
        STARTUP.md
      demo/
        kb/              # macro.md, shopee_public.md, competitors.md
        topline.csv      # synthetic only, not production
        slides/          # synthetic PPTX fixtures
      .gitignore         # .venv/, .env, db.sqlite3, media/, __pycache__/
Never put upload files, real top line, keys, or genuine personnel notes in Git or an unapproved AI provider.
## Partner split
Charles owns UI/UX: the templates and static files for Upload, History, the drawer and feedback, built from his Figma design (see UI_INTEGRATION.md). Faris owns the backend: models and migrations (Reviewer, Deck, ReviewerFeedback), forms, views, URLs, the review runner, deck extraction, top-line validation, context and AI review. The backend already serves a labeled demo fixture, so Charles can build every screen before the real service is ready. Shared scaffold is still one-time, by Faris if he already created it.

## Seven-hour window (10:00–18:00, one-hour break)
- 10:00–10:30: first five minutes: agree this contract, demo business question, work assignments, source permissions. One person each owns macro, Shopee public, competitors (TikTok Shop Indonesia first), and synthetic top-line. Aim for 3 source cards each and a 12-series two-year fixture; don't block coding if some cards are still missing. Faris can scaffold while the others build cards if time is tight.
- 10:30–12:00: Charles turns the Figma design into templates/static per UI_INTEGRATION.md; Faris has models, forms, views and the demo fixture done and starts extraction, deterministic check and stub output. Use one branch per coder. Agree endpoint and provider outputs before starting.
- 12:00–13:00: proposed break, shift to event schedule as needed.
- 13:00–14:00: integrate fixture upload → History/drawer → feedback. Before the teammate on half-day leaves, get their source/fixture handoff and one manual walkthrough, including expected results.
- 14:00–15:15: add live model only through configured project-approved access, plain synthetic inputs, timeouts and schema validation. Other teammate tests edge cases and prepares demo.
- 15:15–16:15: test the second-deck feedback loop, scope isolation and revision-worthy questions. Add Builder download only if main flow passes.
- 16:15–17:00: freeze feature scope, rehearse both live and offline paths; fix only demo blockers.
- 17:00–18:00: buffer, presenter handoff, final demo; use actual judging slots if different.
## Copy/paste prompts (run in order)
### Shared bootstrap, Faris once
> Read AGENTS.md and handbook/*.md. Scaffold config + one reviews app with current Django 5.2 patch, Django templates and SQLite. Create requirements.txt from the clean demo venv; ignore secrets, uploads and SQLite DB. Make and verify a single shared scaffold commit, no external push without my approval. Run system checks. Stop after scaffolding and report commands Charles needs to clone/setup.
### Charles after scaffold
> Use the prompt in handbook/UI_INTEGRATION.md section 9. In short: own reviews/templates/reviews/ and reviews/static/reviews/ only. Turn the Figma design for Upload, History and the detail drawer into those templates using the documented template variables, form field names, URL names and data-* hooks. Don't edit Python files, models or migrations; list any missing data for Faris. Run check and test, then the manual walk-through.
### Faris after scaffold
> Own the backend: models, migrations, forms, views, URLs, reviews/runner.py, reviews/services/ and their tests. Read CONTRACTS.md and DIRECTOR_RUBRIC.md. Models, forms, views and the labeled demo fixture already exist (branch feat/backend-models); keep the UI contract in UI_INTEGRATION.md stable. Then implement PPTX text/table extraction with size limits and warnings, plus deterministic monthly top-line and YoY tests. Next implement the pure review_deck service and labeled offline fixture. Then add the OpenAI provider behind server env configuration, only if approved access is available; validate the output schema and source/slide IDs. Fail cleanly on bad files or model issues. Do not edit UI or contract without checking with Charles.
### Three KB owners — one copy per file
> Build up to three public-source cards for [MACRO: Indonesia then SEA/global only when relevant | SHOPEE: public products and campaigns | COMPETITOR: TikTok Shop Indonesia first]. Each card needs stable ID, title, market, source published date, original URL, a brief paraphrased fact, and a separately labeled question or implication linked to the demo decision. Verify the date and source yourself. If you cannot verify a fact, omit it. No logged-in/internal scraping, no copying whole pages, no private information. Save to your assigned demo/kb Markdown file.
### Top-line owner
> Create clearly synthetic monthly topline.csv in the contract format. Generate all 12 scope/metric series for each complete demo month from 2025–2026, labeled as mock data. Preserve Live orders Nov 2025=1000 and Nov 2026=1120 for the happy path. Use consistent units, no duplicate keys, no presumed sums across overlapping channels. Provide a second test variant with missing Live row and expected result, not a fake zero.
### Integration handoff, together
> Read both branches' diffs and contract. Merge locally; don't rename shared fields to make a test pass. Prove fixture first, then one live synthetic run if approved. Verify TESTS.md and note which checks passed, failed or were skipped. Freeze scope before polishing. Give a 90-second demo script and a labeled offline fallback.

## Bundled demo assets and project skills
Use demo/slides/live-subsidy-table.pptx and live-subsidy-chart.pptx to test text/table vs native chart extraction against demo/topline.csv (all synthetic, Jan 2025–Nov 2026). The two project skills below handbook/skills are opt-in via AGENTS.md; no agent installation is required. The team still chooses and verifies public KB cards, implements the Django app, and checks live API access.

## First 30 minutes: copy, run, prove one thing
1. Faris, open the existing folder that contains manage.py. Extract this revision next to manage.py. Update only the handbook files you haven't locally customized; compare any customized files. Do not run startproject again.
2. Faris, in PowerShell run:
   ```powershell
   & .\.venv\Scripts\python.exe manage.py check
   & .\.venv\Scripts\python.exe manage.py test
   & .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
   ```
   Open http://127.0.0.1:8000/ to confirm the existing scaffold loads. Ctrl+C stops the server. If manage.py exists but .venv is missing, use only the existing-project section at the top of STARTUP.md. Do not run startproject or startapp again. If dependencies are missing, install them from requirements.txt (when present) in a project virtual environment first.
3. Agree on one approved private repo and one base commit; verify git status and .gitignore before staging anything. Never commit .env, .venv, db.sqlite3 or real files. Charles clones that same repo, creates his venv, installs shared requirements, and runs migrate/check. Use branches feat/upload-history and feat/deck-processing to keep ownership separate. Either coder may create the shared scaffold only if it does not exist; before an external push ask the person controlling that repo.
4. Charles: “Read AGENTS.md, BUILD.md, CONTRACTS.md, and DESIGN.md. I own the UI. Read handbook/UI_INTEGRATION.md, then restyle the Upload screen from my Figma design using the existing template variables, form field names and data-* hooks. Then History and the drawer. Do not edit Python files, call the real API or edit reviews/services. Show me a working local page and the check you ran before adding anything else.”
5. Faris: “Read AGENTS.md, BUILD.md, CONTRACTS.md and DIRECTOR_RUBRIC.md. I own deck processing. First extract text and the table from demo/slides/live-subsidy-table.pptx and calculate +12% YoY for Live from demo/topline.csv. Add one focused automated test first. No API, UI or schema changes yet. Make the native chart fixture the next test. Return exactly the contract fields.”
6. Together: render Faris’s verified payload in Charles’s History drawer. Next add synthetic reviewer notes and a live OpenAI call only if approved access is ready. For the demo, stay with dummy data. Tell each other which exact check passed before moving on.
