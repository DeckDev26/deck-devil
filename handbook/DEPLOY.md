# Deploy to Railway (deckdevil.com)
Local development is unchanged: no env vars → DEBUG on, SQLite, `runserver`.
On Railway, `RAILWAY_ENVIRONMENT` is set, so DEBUG defaults to off and the settings below apply.

## What the repo provides
- `railway.json`: Railpack build; start = `migrate` → `collectstatic` → `gunicorn config.wsgi` (2 workers × 4 threads, 300 s timeout because a review runs inside the request).
- WhiteNoise serves `/static/` from `staticfiles/` (git-ignored, built on start).
- `DATABASE_URL` switches the DB to Postgres via dj-database-url; without it SQLite is used.
- `.python-version` pins Python 3.10 (same as the local venv).

## One-time setup in Railway
1. New project → Deploy from the GitHub repo (branch `main`).
2. Add a **Postgres** service. In the app service's Variables add `DATABASE_URL=${{Postgres.DATABASE_URL}}`.
3. Add a **Volume** to the app service, mount path `/data`, and set `PRIVATE_UPLOAD_ROOT=/data/private_uploads`. Uploaded decks and slide pictures live on disk, not in Postgres; without the Volume they are lost on every redeploy.
4. Variables (Railway only, never in Git or chat):
   - `DJANGO_SECRET_KEY` — new random value: `python -c "import secrets; print(secrets.token_urlsafe(50))"`
   - `DJANGO_ALLOWED_HOSTS=deckdevil.com,www.deckdevil.com`
   - `DECK_REVIEW_MODE=service`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_TIMEOUT_SECONDS=60`
   - `SLIDE_PREVIEWS=0` unless LibreOffice is added to the image (Railpack has no `soffice`; previews are skipped quietly either way).
5. Settings → Networking: generate a Railway domain to smoke-test (it is added to ALLOWED_HOSTS automatically), then add custom domain `deckdevil.com` (+ `www`) and create the DNS records Railway shows.

## Notes
- Security headers on when DEBUG is off: HTTPS redirect, secure cookies, proxy SSL header. `DJANGO_SECURE_HSTS_SECONDS` defaults to 0; raise it once HTTPS on deckdevil.com is confirmed.
- Check config before go-live: `DJANGO_DEBUG=0 DJANGO_SECRET_KEY=... python manage.py check --deploy`.
- The app has no login yet (CONTRACTS.md: one fake `demo` workspace). On a public domain anyone can upload decks, read all decks and spend the OpenAI key. Keep data synthetic.
