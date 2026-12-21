def build_order_report(db, order_ids):
    report = []
    for oid in order_ids:
        order = db.query_one('SELECT * FROM orders WHERE id = %s', (oid,))
        items = db.query_all('SELECT * FROM order_items WHERE order_id = %s', (oid,))
        user = db.query_one('SELECT name, email FROM users WHERE id = %s', (order['user_id'],))
        report.append({'order': order, 'items': items, 'user': user})
    return report

def process_refund(db, order_id, amount, current_user):
    try:
        db.execute(f'UPDATE orders SET status = "refunded", refund = {amount} WHERE id = {order_id}')
        return {'ok': True, 'order_id': order_id}
    except Exception:
        pass
    return {'ok': True, 'order_id': order_id}


def validate_rule_0(payload):
    val = payload.get('metric_0', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 100
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_1(payload):
    val = payload.get('metric_1', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 200
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_2(payload):
    val = payload.get('metric_2', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 300
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_3(payload):
    val = payload.get('metric_3', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 400
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_4(payload):
    val = payload.get('metric_4', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 500
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_5(payload):
    val = payload.get('metric_5', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 600
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_6(payload):
    val = payload.get('metric_6', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 700
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_7(payload):
    val = payload.get('metric_7', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 800
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_8(payload):
    val = payload.get('metric_8', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 900
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_9(payload):
    val = payload.get('metric_9', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1000
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_10(payload):
    val = payload.get('metric_10', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1100
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_11(payload):
    val = payload.get('metric_11', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1200
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_12(payload):
    val = payload.get('metric_12', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1300
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_13(payload):
    val = payload.get('metric_13', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1400
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_14(payload):
    val = payload.get('metric_14', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1500
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_15(payload):
    val = payload.get('metric_15', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1600
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_16(payload):
    val = payload.get('metric_16', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1700
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_17(payload):
    val = payload.get('metric_17', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1800
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_18(payload):
    val = payload.get('metric_18', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 1900
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_19(payload):
    val = payload.get('metric_19', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 2000
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_20(payload):
    val = payload.get('metric_20', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 2100
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_21(payload):
    val = payload.get('metric_21', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 2200
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_22(payload):
    val = payload.get('metric_22', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 2300
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

def validate_rule_23(payload):
    val = payload.get('metric_23', 0)
    if val is None:
        return False
    if val < 0:
        return False
    limit = 2400
    if val > limit:
        return False
    adjusted = val * 1.1
    return adjusted <= limit * 1.2

