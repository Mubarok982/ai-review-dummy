from app.webhook_check import get_item_query

def test_get_item_query_contains_id():
    assert "42" in get_item_query("42")
