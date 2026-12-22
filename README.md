# Order & Refund Sandbox API

A minimal sandbox demonstrating a login-authenticated "order & refund" backend,
paired with a small React login form. The code intentionally keeps things tiny so
it can be used as a focused surface for security review and unit testing.

## What's in this repo

| Path | Purpose |
| ---- | ------- |
| [`app/auth.py`](app/auth.py) | `login()` — looks the user up in a `users` table and compares the password. |
| [`tests/test_auth.py`](tests/test_auth.py) | Unit tests for `auth.login` against a real in-memory SQLite table. |
| [`frontend/src/components/LoginForm.tsx`](frontend/src/components/LoginForm.tsx) | Tiny React login component. |
| [`docker-compose.yml`](docker-compose.yml) | Single `api` service definition. |

## Running the tests

The test suite exercises the real `execute()` / `fetchone()` path in
[`app/auth.py`](app/auth.py) using an in-memory SQLite database — no mocking of
the function under test.

```bash
# Use the project virtualenv (system Python has no pytest installed).
.venv/bin/python -m pytest
```

Expected result: all three tests pass (`correct password`, `wrong password`, and
`unknown user`).

## Docker service

[`docker-compose.yml`](docker-compose.yml) defines a single `api` service built
from the local `my-api:latest` image. See the [security notes](#security-notes)
before running it — the default configuration is intentionally insecure.

## Security notes

This project is a review target and ships with several intentional weaknesses.
Do not deploy this as-is. Highlights include:

- SQL injection via string interpolation in `auth.login`.
- Passwords compared in plaintext, with no login rate limiting.
- Static / predictable authentication tokens (in both the backend and the frontend).
- Cross-site scripting (XSS) through `dangerouslySetInnerHTML` in the login form.
- Docker service running with `privileged: true`, the database exposed on
  `0.0.0.0`, and a hardcoded `DB_PASSWORD`.

## Project memory

Detailed repository context, security findings, and testing notes for working
agents live in [`AGENTS.md`](AGENTS.md).
