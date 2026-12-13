import sqlite3

import pytest
from openpyxl import Workbook

from import_phrases import import_entries, read_entries


def workbook_path(tmp_path, rows):
    path = tmp_path / 'synthetic.xlsx'
    book = Workbook()
    book.active.title = 'Sheet1'
    book.active.append(['row', 'number', 'grammar', 'phrase', 'meaning'])
    for row in rows:
        book.active.append(row)
    book.save(path)
    book.close()
    return path


def test_reader_preserves_complex_notation(tmp_path):
    path = workbook_path(tmp_path, [
        [1, 1, None, "change one's mind", '架空の意味'],
        [2, '-', 1, 'grammar only', '構文'],
        [3, 2, None, 'give A a hand', '架空の意味'],
    ])
    entries = read_entries(path)
    assert [entry['phrase'] for entry in entries] == ["change one's mind", 'give A a hand']
    assert [entry['row'] for entry in entries] == [2, 4]


@pytest.mark.parametrize('rows', [
    [[1, 1, None, None, 'meaning']],
    [[1, 1, None, 'phrase', None]],
    [[1, 1, None, 'a', 'meaning'], [2, 1, None, 'b', 'meaning']],
    [[1, 1, None, 'a', 'meaning'], [2, 2, None, 'a', 'meaning']],
])
def test_invalid_workbook_rejected(tmp_path, rows):
    with pytest.raises(ValueError):
        read_entries(workbook_path(tmp_path, rows))


def test_import_idempotent_and_links_original_labels(isolated_test_data):
    entries = [{'phrase': "change one's mind", 'meaning': '架空の意味'},
               {'phrase': 'give A a hand', 'meaning': '架空の意味'}]
    first = import_entries(entries, isolated_test_data['db_path'], 'Synthetic Imported Book')
    second = import_entries(entries, isolated_test_data['db_path'], 'Synthetic Imported Book')
    assert first['added_links'] == 2
    assert second['added_links'] == 0
    assert first['book_id'] == second['book_id']
    assert second['after'] == 2


def test_transaction_rolls_back_on_database_error(isolated_test_data):
    path = isolated_test_data['db_path']
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TRIGGER fail_phrase BEFORE INSERT ON phrases WHEN NEW.phrase='fail' BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(sqlite3.IntegrityError):
        import_entries([{'phrase': 'good', 'meaning': '架空'}, {'phrase': 'fail', 'meaning': '架空'}], path, 'Rollback Book')
    conn = sqlite3.connect(path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM phrase_books WHERE name='Rollback Book'").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM phrases WHERE phrase='good'").fetchone()[0] == 0
    finally:
        conn.close()


def test_missing_database_does_not_create_file(tmp_path):
    path = tmp_path / 'typo.db'
    with pytest.raises(sqlite3.OperationalError):
        import_entries([{'phrase': 'phrase', 'meaning': '架空'}], path, 'Book')
    assert not path.exists()
