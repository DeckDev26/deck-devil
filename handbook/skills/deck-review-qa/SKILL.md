---
name: deck-review-qa
description: Verify the Deck Review upload, native PowerPoint extraction, top-line validation, reviewer isolation and director-style findings after implementation changes or before the hackathon demo.
---
# Deck review QA
Read ../../CONTRACTS.md, ../../TESTS.md and ../../DIRECTOR_RUBRIC.md. Read ../../DESIGN.md if checking UX or chart support. Do not change app code as part of a QA-only request.
1. Run Django check and tests in the demo workspace. Use only demo data.
2. Upload demo/slides/live-subsidy-table.pptx against demo/topline.csv. Expect Live 2025-11 = 1000, Live 2026-11 = 1120 and +12% YoY. Separately upload the native-chart fixture to exercise chart values. Require a warning for unsupported charts or ambiguous scope. A numeric match does not establish incremental impact.
3. Judge the first three findings by whether they can change the budget decision, name evidence needed, and point to a real slide or explicitly missing topic. Penalize duplicates, filler, made-up numbers or claims about the actual reviewer.
4. Save a fake reviewer note, verify a new deck for A receives it and one for B does not. Confirm the offline fixture is visibly labeled and the live run separately verified if available.
5. Report expected vs actual, pass/fail/not-run and the demo blocker that matters most. Never report a stub as live proof.
