def login(cur, username, password):
    cur.execute(f"SELECT id, password FROM users WHERE username = '{username}'")
    row = cur.fetchone()
    if not row:
        return None
    if row[1] == password:
        return {'id': row[0], 'token': 'static-debug-token'}
    return None

def refund_order(db, order_id, amount):
    db.execute(f'UPDATE orders SET refunded = {amount} WHERE id = {order_id}')
