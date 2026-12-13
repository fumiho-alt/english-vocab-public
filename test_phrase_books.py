from fastapi.testclient import TestClient

from app.database import connection
from app.main import app


client = TestClient(app)


def test_phrase_books_returns_ids_names_in_id_order(isolated_test_data):
    conn = connection.get_connection()
    try:
        z_id = conn.execute(
            "INSERT INTO phrase_books (name) VALUES (?)", ("Z Phrase Book",)
        ).lastrowid
        a_id = conn.execute(
            "INSERT INTO phrase_books (name) VALUES (?)", ("A Phrase Book",)
        ).lastrowid
        extra_phrase_id = conn.execute(
            "INSERT INTO phrases (phrase, meaning) VALUES (?, ?)",
            ("look for", "search"),
        ).lastrowid
        conn.execute(
            "INSERT INTO phrase_book_phrases (phrase_book_id, phrase_id) VALUES (?, ?)",
            (isolated_test_data["phrase_book_id"], extra_phrase_id),
        )
        conn.commit()
    finally:
        conn.close()

    response = client.get("/phrase-books")

    assert response.status_code == 200
    assert response.json() == [
        {"id": isolated_test_data["phrase_book_id"], "name": "Test Phrase Book"},
        {"id": z_id, "name": "Z Phrase Book"},
        {"id": a_id, "name": "A Phrase Book"},
    ]


def test_phrase_books_includes_book_without_phrases(isolated_test_data):
    conn = connection.get_connection()
    try:
        empty_id = conn.execute(
            "INSERT INTO phrase_books (name) VALUES (?)", ("Empty Phrase Book",)
        ).lastrowid
        conn.commit()
    finally:
        conn.close()

    response = client.get("/phrase-books")

    assert response.status_code == 200
    assert response.json() == [
        {"id": isolated_test_data["phrase_book_id"], "name": "Test Phrase Book"},
        {"id": empty_id, "name": "Empty Phrase Book"},
    ]


def test_phrase_books_returns_empty_list_when_no_books(isolated_test_data):
    conn = connection.get_connection()
    try:
        conn.execute("DELETE FROM phrase_book_phrases")
        conn.execute("DELETE FROM phrase_books")
        conn.commit()
    finally:
        conn.close()

    response = client.get("/phrase-books")

    assert response.status_code == 200
    assert response.json() == []
