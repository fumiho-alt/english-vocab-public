import pytest

from app.database import connection
from database import create_tables


@pytest.fixture
def isolated_test_data(tmp_path, monkeypatch):
    """Create a fresh temporary database and synthetic data for one test."""
    test_db_path = tmp_path / "test.db"
    monkeypatch.setattr(connection, "DB_PATH", str(test_db_path))
    create_tables()

    with connection.get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO vocab_books (name) VALUES (?)",
            ("Test Vocabulary Book",),
        )
        vocab_book_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO phrase_books (name) VALUES (?)",
            ("Test Phrase Book",),
        )
        phrase_book_id = cursor.lastrowid

        for word, meaning in [
            ("run", "走る"),
            ("book", "本"),
            ("take", "取る"),
        ]:
            cursor.execute(
                "INSERT INTO words (word, meaning) VALUES (?, ?)",
                (word, meaning),
            )
            word_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO vocab_book_words (vocab_book_id, word_id) VALUES (?, ?)",
                (vocab_book_id, word_id),
            )

        cursor.execute(
            "INSERT INTO phrases (phrase, meaning) VALUES (?, ?)",
            ("take care of", "世話をする"),
        )
        phrase_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO phrase_book_phrases (phrase_book_id, phrase_id) VALUES (?, ?)",
            (phrase_book_id, phrase_id),
        )
        conn.commit()

    try:
        yield {
            "vocab_book_id": vocab_book_id,
            "phrase_book_id": phrase_book_id,
            "db_path": test_db_path,
        }
    finally:
        test_db_path.unlink(missing_ok=True)
