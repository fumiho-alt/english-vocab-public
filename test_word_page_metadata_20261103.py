from fastapi.testclient import TestClient
from app.main import app
from app.database.connection import get_connection

client = TestClient(app)


def test_word_metadata_keeps_missing_page_null(isolated_test_data):
    response = client.get(f"/vocab-books/{isolated_test_data['vocab_book_id']}/words")
    assert response.status_code == 200
    words = {row['word']: row for row in response.json()}
    assert words['run']['meaning'] == '走る'
    assert words['run']['page'] is None


def test_word_page_belongs_to_selected_book_relation(isolated_test_data):
    original = isolated_test_data['vocab_book_id']
    with get_connection() as conn:
        word_id = conn.execute("SELECT id FROM words WHERE word='run'").fetchone()[0]
        conn.execute('UPDATE vocab_book_words SET page=12 WHERE vocab_book_id=? AND word_id=?', (original, word_id))
        other = conn.execute("INSERT INTO vocab_books(name) VALUES ('Other synthetic book')").lastrowid
        conn.execute('INSERT INTO vocab_book_words(vocab_book_id,word_id,page) VALUES (?,?,?)', (other,word_id,99))
    for book_id,page in [(original,12),(other,99)]:
        words = {row['word']:row for row in client.get(f'/vocab-books/{book_id}/words').json()}
        assert words['run']['page'] == page
        assert words['run']['meaning'] == '走る'


def test_empty_book_metadata_is_empty_list(isolated_test_data):
    with get_connection() as conn:
        book_id = conn.execute("INSERT INTO vocab_books(name) VALUES ('Empty synthetic book')").lastrowid
    assert client.get(f'/vocab-books/{book_id}/words').json() == []
