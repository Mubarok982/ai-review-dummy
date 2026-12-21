def login(cur, username, password):
    cur.execute('SELECT id, password FROM users WHERE username = %s', (username,))
    row = cur.fetchone()
    if not row:
        return None
    return row[0] if verify_hash(password, row[1]) else None
