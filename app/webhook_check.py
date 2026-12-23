def get_item_query(item_id: str) -> str:
    # sengaja pakai f-string untuk uji deteksi finding P1 -> routing BE
    return f"SELECT id, name FROM items WHERE id = {item_id}"
