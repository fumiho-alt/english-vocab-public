from app.database.connection import get_connection


def get_selected_vocab_books(book_ids):
    if not book_ids:
        return []
    placeholders = ",".join("?" for _ in book_ids)
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT b.id, b.name, w.word
            FROM vocab_books b
            LEFT JOIN vocab_book_words link ON link.vocab_book_id = b.id
            LEFT JOIN words w ON w.id = link.word_id
            WHERE b.id IN ({placeholders})
            ORDER BY b.id, w.word
            """,
            tuple(book_ids),
        ).fetchall()
    return group_books(rows)


def get_selected_phrase_books(book_ids):
    if not book_ids:
        return []
    placeholders = ",".join("?" for _ in book_ids)
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT b.id, b.name, p.phrase
            FROM phrase_books b
            LEFT JOIN phrase_book_phrases link ON link.phrase_book_id = b.id
            LEFT JOIN phrases p ON p.id = link.phrase_id
            WHERE b.id IN ({placeholders})
            ORDER BY b.id, p.phrase
            """,
            tuple(book_ids),
        ).fetchall()
    return group_books(rows)


def group_books(rows):
    books = {}
    for book_id, name, expression in rows:
        book = books.setdefault(book_id, {"id": book_id, "name": name, "expressions": set()})
        if expression is not None:
            book["expressions"].add(expression)
    return list(books.values())
