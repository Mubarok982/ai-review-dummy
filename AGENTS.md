# AGENTS.md — Repository memory

## Project
Minimal "Order & Refund Sandbox API" + a tiny React login component. Committed source is small:
- `app/auth.py` — login (SQL lookup + plaintext compare, static token)
- `tests/test_auth.py` — trivial passing test (`assert True`)
- `frontend/src/components/LoginForm.tsx` — React login form
- `docker-compose.yml` — single `api` service

Note: `app/__pycache__/*.pyc` are STALE artifacts from a different code version (db/config/main/order_service/batch_processor). They are NOT tracked in git and were not used for this review.

## Security findings (2026-12-22)
See full report delivered to user. Critical issues: SQL injection, plaintext password compare + no rate limit, static/predictable auth tokens (backend + frontend), XSS via dangerouslySetInnerHTML, Docker `privileged: true` + DB exposed on 0.0.0.0 + hardcoded `DB_PASSWORD`.

## Testing
- Only existing test was `tests/test_auth.py` which did `assert True` — no real coverage.
- Now covers `app.auth.login` with a real in-memory SQLite `users` table (correct password, wrong password, unknown user) — exercises the true execute()/fetchone() path, no mocking of the function under test.
- Run tests with the venv: `.venv/bin/python -m pytest` (system python has NO pytest). venv has pytest 9.2.0 + fastapi/pydantic/uvicorn.
