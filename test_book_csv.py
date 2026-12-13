import csv
import sqlite3
import pytest
from app.database import connection
from import_books_csv import import_book_csv


def source(tmp_path, text):
    p = tmp_path / "book.csv"
    p.write_text(text, encoding="utf-8-sig")
    return p


@pytest.mark.parametrize("kind,column", [("vocab", "word"), ("phrase", "phrase")])
def test_two_books_shared_entry_and_idempotence(tmp_path, isolated_test_data, kind, column):
    p = source(tmp_path, f"{column},meaning\nexample,架空の意味\nexample,架空の意味\n")
    a = import_book_csv(p, kind, "架空教材A", isolated_test_data["db_path"], True)
    b = import_book_csv(p, kind, "架空教材B", isolated_test_data["db_path"], True)
    again = import_book_csv(p, kind, "架空教材A", isolated_test_data["db_path"], True)
    assert a["duplicates_in_file"] == b["duplicates_in_file"] == 1
    assert a["book_id"] != b["book_id"]
    assert a["added_links"] == b["added_links"] == 1
    assert again["added_links"] == 0
    assert again["total_links"] == 1


@pytest.mark.parametrize("text", [
    "word,meaning\nrun,走る\n", "phrase,meaning\n,意味\n",
    "phrase,meaning\nexample,\n", "phrase,meaning\nexample,意味,余分\n",
    "phrase,meaning\nexample\n", "phrase,meaning\n",
    "phrase,meaning\nexample,意味A\nexample,意味B\n",
    'phrase,meaning\nexample,"unterminated',
])
def test_invalid_file_cannot_create_book(tmp_path, isolated_test_data, text):
    p = source(tmp_path, text)
    with pytest.raises((ValueError, csv.Error)):
        import_book_csv(p, "phrase", "Invalid", isolated_test_data["db_path"], True)
    with connection.get_connection() as conn:
        assert conn.execute("SELECT count(*) FROM phrase_books WHERE name='Invalid'").fetchone()[0] == 0


def test_audit_never_creates_database(tmp_path):
    p = source(tmp_path, "phrase,meaning\nexample,意味\n")
    db = tmp_path / "not-created.db"
    assert import_book_csv(p, "phrase", "架空", db)["applied"] is False
    assert not db.exists()
    with pytest.raises(sqlite3.OperationalError):
        import_book_csv(p, "phrase", "架空", db, True)
    assert not db.exists()


def test_existing_meaning_is_preserved(tmp_path, isolated_test_data):
    p = source(tmp_path, "word,meaning\nrun,別の教材の意味\n")
    report = import_book_csv(p, "vocab", "架空", isolated_test_data["db_path"], True)
    assert report["preserved_meaning_conflicts"] == 1
    with connection.get_connection() as conn:
        assert conn.execute("SELECT meaning FROM words WHERE word='run'").fetchone()[0] == "走る"


def test_transaction_rolls_back_late_db_error(tmp_path, isolated_test_data):
    p = source(tmp_path, "phrase,meaning\nnew phrase,意味\nbad phrase,意味\n")
    with connection.get_connection() as conn:
        conn.execute("CREATE TRIGGER reject_bad BEFORE INSERT ON phrases WHEN NEW.phrase='bad phrase' BEGIN SELECT RAISE(ABORT,'test'); END")
    with pytest.raises(sqlite3.IntegrityError):
        import_book_csv(p, "phrase", "Rollback", isolated_test_data["db_path"], True)
    with connection.get_connection() as conn:
        assert conn.execute("SELECT count(*) FROM phrase_books WHERE name='Rollback'").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM phrases WHERE phrase='new phrase'").fetchone()[0] == 0
