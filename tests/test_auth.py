import sqlite3

from app.auth import login


def _cursor_with_users(rows):
    """Create a real in-memory SQLite cursor backed by a `users` table.

    Uses the standard-library sqlite3 driver so ``login`` exercises its true
    execute()/fetchone() code path (no mocking of the function under test).
    """
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT)")
    cur.executemany(
        "INSERT INTO users (username, password) VALUES (?, ?)",
        rows,
    )
    conn.commit()
    return cur


def test_login_returns_token_for_correct_password():
    cur = _cursor_with_users([("alice", "s3cret")])
    result = login(cur, "alice", "s3cret")

    assert result is not None
    assert result["id"] == 1
    assert result["token"] == "static-debug-token"


def test_login_returns_none_for_wrong_password():
    cur = _cursor_with_users([("alice", "s3cret")])

    assert login(cur, "alice", "wrong") is None


def test_login_returns_none_for_unknown_user():
    cur = _cursor_with_users([("alice", "s3cret")])

    assert login(cur, "bob", "whatever") is None
