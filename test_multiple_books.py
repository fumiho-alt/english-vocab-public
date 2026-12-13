import pytest
from fastapi.testclient import TestClient

from app.database import connection
from app.main import app

client = TestClient(app)


@pytest.fixture
def books(isolated_test_data):
    # The existing fixture has already switched connections to a temporary DB.
    with connection.get_connection() as conn:
        def add_book(table, name):
            return conn.execute(f"INSERT INTO {table}(name) VALUES (?)", (name,)).lastrowid

        def link_words(book_id, expressions):
            for word in expressions:
                conn.execute("INSERT OR IGNORE INTO words(word) VALUES (?)", (word,))
                word_id = conn.execute("SELECT id FROM words WHERE word=?", (word,)).fetchone()[0]
                conn.execute("INSERT INTO vocab_book_words(vocab_book_id,word_id) VALUES (?,?)", (book_id, word_id))

        def link_phrase(book_id, phrase):
            conn.execute("INSERT OR IGNORE INTO phrases(phrase) VALUES (?)", (phrase,))
            phrase_id = conn.execute("SELECT id FROM phrases WHERE phrase=?", (phrase,)).fetchone()[0]
            conn.execute("INSERT INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)", (book_id, phrase_id))

        a = add_book('vocab_books', 'Vocabulary A')
        b = add_book('vocab_books', 'Vocabulary B')
        empty = add_book('vocab_books', 'Empty Vocabulary')
        c = add_book('vocab_books', 'Unselected Vocabulary')
        pa = add_book('phrase_books', 'Phrases A')
        pb = add_book('phrase_books', 'Phrases B')
        pe = add_book('phrase_books', 'Empty Phrases')
        link_words(a, ['apple', 'run', 'dog'])
        link_words(b, ['apple', 'book', 'take', 'care', 'cat'])
        link_words(c, ['legislation'])
        link_phrase(pa, 'take care of')
        link_phrase(pb, 'take care of')
        conn.commit()
    return {'a': a, 'b': b, 'c': c, 'empty': empty, 'pa': pa, 'pb': pb, 'pe': pe}


def post(text, vocab_ids, phrase_ids):
    return client.post('/analyze', json={
        'text': text, 'vocab_book_ids': vocab_ids, 'phrase_book_ids': phrase_ids,
    })


def test_word_sources_and_frequency(books):
    response = post('apples, apples, books, dogs, legislation.', [books['a'], books['b']], [])
    assert response.status_code == 200
    data = response.json()
    assert data['expected_words'] == ['apple', 'book', 'dog']
    assert data['expected_word_frequency'] == {'apple': 2, 'book': 1, 'dog': 1}
    assert data['unknown_words'] == ['legislation']
    assert data['word_sources']['apple'] == [
        {'id': books['a'], 'name': 'Vocabulary A'},
        {'id': books['b'], 'name': 'Vocabulary B'},
    ]
    assert data['word_sources']['book'] == [{'id': books['b'], 'name': 'Vocabulary B'}]
    assert data['word_sources']['legislation'] == []
    assert data['target_count'] == 5
    assert data['covered_count'] == 4
    assert data['coverage'] == 80.0
    assert [b['covered_count'] for b in data['vocab_book_coverages']] == [3, 3]
    assert [b['coverage'] for b in data['vocab_book_coverages']] == [60.0, 60.0]


def test_shared_phrase_not_double_counted(books):
    response = post('I took care of my dog and took care of my cat.', [books['a'], books['b']], [books['pa'], books['pb']])
    assert response.status_code == 200
    data = response.json()
    assert data['found_phrases'] == ['take care of']
    assert data['phrase_frequency'] == {'take care of': 2}
    assert data['expected_words'] == ['cat', 'dog']
    assert len(data['phrase_sources']['take care of']) == 2
    assert data['target_count'] == 6
    assert data['covered_count'] == 6
    assert data['coverage'] == 100.0
    assert [b['covered_count'] for b in data['vocab_book_coverages']] == [1, 5]
    assert [b['covered_count'] for b in data['phrase_book_coverages']] == [4, 4]
    assert [b['coverage'] for b in data['phrase_book_coverages']] == [66.7, 66.7]


def test_agreed_a_b_example_same_denominator(books):
    text = 'I took care of my dog and took care of my cat.'
    a = post(text, [books['a']], [books['pa']]).json()
    b = post(text, [books['b']], [books['pe']]).json()
    assert a['target_count'] == b['target_count'] == 6
    assert a['covered_count'] == b['covered_count'] == 5
    assert a['coverage'] == b['coverage'] == 83.3


def test_duplicate_ids_do_not_duplicate_sources(books):
    response = post('apples, apples.', [books['a'], books['a']], [])
    data = response.json()
    assert response.status_code == 200
    assert data['expected_word_frequency'] == {'apple': 2}
    assert len(data['word_sources']['apple']) == 1
    assert len(data['vocab_book_coverages']) == 1


def test_empty_book_is_valid_and_scores_zero(books):
    response = post('Apples, books.', [books['empty']], [])
    assert response.status_code == 200
    data = response.json()
    assert data['coverage'] == 0.0
    assert data['target_count'] == 2
    assert data['vocab_book_coverages'] == [{
        'id': books['empty'], 'name': 'Empty Vocabulary', 'covered_count': 0, 'coverage': 0.0,
    }]


def test_phrase_only_selection(books):
    response = post('I took care of my dog.', [], [books['pa']])
    assert response.status_code == 200
    data = response.json()
    assert data['target_count'] == 3
    assert data['covered_count'] == 2
    assert data['coverage'] == 66.7
    assert data['vocab_book_coverages'] == []
    assert data['word_sources']['dog'] == []


def test_ignore_only_denominator_zero(books):
    response = post('I am in the', [books['a']], [books['pa']])
    assert response.status_code == 200
    data = response.json()
    assert data['target_count'] == data['covered_count'] == 0
    assert data['coverage'] == 0
    assert all(b['coverage'] == 0 for b in data['vocab_book_coverages'] + data['phrase_book_coverages'])


def test_names_use_common_target_for_each_book(books):
    response = post('John bought a book in London.', [books['a'], books['b']], [])
    assert response.status_code == 200
    data = response.json()
    assert data['target_count'] == 2
    assert data['coverage'] == 50
    assert [b['coverage'] for b in data['vocab_book_coverages']] == [0, 50]


@pytest.mark.parametrize('ids', [[], [0], [-1], ['1'], [True], 1])
def test_invalid_selection(books, ids):
    response = post('An apple.', ids, [])
    assert response.status_code == 422


@pytest.mark.parametrize('kind', ['vocab', 'phrase'])
def test_invalid_book_among_valid_ids(books, kind):
    vs = [books['a'], 9999] if kind == 'vocab' else [books['a']]
    ps = [books['pa'], 9999] if kind == 'phrase' else [books['pa']]
    assert post('An apple.', vs, ps).status_code == 404
