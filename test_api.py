from fastapi.testclient import TestClient

from app.database import connection
from app.main import app


client = TestClient(app)


def test_analyze_endpoint(isolated_test_data):
    response = client.post(
        "/analyze",
        json={
            "text": "I was running and took care of my dogs",
            "vocab_book_ids": [isolated_test_data["vocab_book_id"]],
            "phrase_book_ids": [isolated_test_data["phrase_book_id"]],
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert "run" in data["expected_words"]
    assert "take care of" in data["found_phrases"]
    assert "dog" in data["unknown_words"]
    assert data["coverage"] == 75.0


def test_analyze_missing_text(isolated_test_data):
    response = client.post("/analyze", json={})
    assert response.status_code == 422


def test_analyze_unknown_vocab_book(isolated_test_data):
    response = client.post(
        "/analyze",
        json={
            "text": "I was running",
            "vocab_book_ids": [9999],
            "phrase_book_ids": [isolated_test_data["phrase_book_id"]],
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Vocab book not found"


def test_get_words_by_vocab_book(isolated_test_data):
    response = client.get(
        f"/vocab-books/{isolated_test_data['vocab_book_id']}/words"
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_get_vocab_books_endpoint(isolated_test_data):
    response = client.get("/vocab-books")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["name"] == "Test Vocabulary Book"


def test_delete_vocab_book_endpoint(isolated_test_data):
    vocab_book_id = isolated_test_data["vocab_book_id"]
    response = client.delete(f"/vocab-books/{vocab_book_id}")
    assert response.status_code == 200
    assert response.json()["message"] == "deleted"


def test_deleted_vocab_book_is_removed(isolated_test_data):
    vocab_book_id = isolated_test_data["vocab_book_id"]
    delete_response = client.delete(f"/vocab-books/{vocab_book_id}")
    assert delete_response.status_code == 200

    get_response = client.get("/vocab-books")
    assert get_response.status_code == 200
    books = get_response.json()
    assert all(book["id"] != vocab_book_id for book in books)


def test_analyze_unknown_phrase_book(isolated_test_data):
    response = client.post(
        "/analyze",
        json={
            "text": "I was running",
            "vocab_book_ids": [isolated_test_data["vocab_book_id"]],
            "phrase_book_ids": [9999],
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Phrase book not found"


def test_analyze_empty_text(isolated_test_data):
    response = client.post(
        "/analyze",
        json={
            "text": "",
            "vocab_book_ids": [isolated_test_data["vocab_book_id"]],
            "phrase_book_ids": [isolated_test_data["phrase_book_id"]],
        },
    )
    assert response.status_code == 422


def test_analyze_whitespace_text(isolated_test_data):
    response = client.post(
        "/analyze",
        json={
            "text": "   ",
            "vocab_book_ids": [isolated_test_data["vocab_book_id"]],
            "phrase_book_ids": [isolated_test_data["phrase_book_id"]],
        },
    )
    assert response.status_code == 422


def test_api_uses_temporary_database(isolated_test_data):
    test_db_path = isolated_test_data["db_path"]
    assert test_db_path.name == "test.db"
    assert test_db_path.exists()
    assert connection.DB_PATH == str(test_db_path)
