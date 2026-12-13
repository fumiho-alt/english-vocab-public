import pytest
from fastapi.testclient import TestClient

from analyze import analyze_text, nlp
from app.database import connection
from app.main import app
from phrase_patterns import compile_phrase


@pytest.mark.parametrize('text', [
    'I changed my mind.', 'She changed her mind.',
    'They changed their minds.', "I changed Mary's mind.",
    "I changed the younger teacher's mind.",
])
def test_ownership_and_inflection(text):
    result = analyze_text(text, set(), {"change one's mind"})
    assert result['found_phrases'] == ["change one's mind"]
    match = result['phrase_matches'][0]
    assert text[match['start_char']:match['end_char']] == match['text']


@pytest.mark.parametrize('text', ["Tom's changed his plan.", 'I changed the plan.', 'I changed her schedule.', 'I changed. My mind wandered.'])
def test_ownership_false_positives(text):
    assert analyze_text(text, set(), {"change one's mind"})['found_phrases'] == []


@pytest.mark.parametrize('text', ['I felt at ease.', 'I felt at my ease.'])
def test_optional_ownership(text):
    assert analyze_text(text, set(), {"at (one's) ease"})['found_phrases'] == ["at (one's) ease"]


@pytest.mark.parametrize('text', ['She relied on herself.', 'They relied on themselves.'])
def test_reflexive(text):
    assert analyze_text(text, set(), {'rely on oneself'})['found_phrases'] == ['rely on oneself']


@pytest.mark.parametrize('text', ['I gave him a hand.', 'I gave my younger brother a hand.'])
def test_multiword_object(text):
    result = analyze_text(text, set(), {'give A a hand'})
    assert result['found_phrases'] == ['give A a hand']
    assert result['phrase_matches'][0]['text'].startswith('gave ')
    # Slot fillers do not become textbook vocabulary.
    if 'brother' in text:
        assert 'brother' in result['unknown_words']
        assert result['covered_count'] == 2


@pytest.mark.parametrize('text', ['I gave him a book.', 'I gave a speech. Then a hand moved.', 'I gave him directions and later shook a hand.'])
def test_object_false_positives(text):
    assert analyze_text(text, set(), {'give A a hand'})['found_phrases'] == []


@pytest.mark.parametrize('text', ['We acted on the advice.', 'We acted upon the advice.'])
def test_alternative_preposition(text):
    result = analyze_text(text, set(), {'act on 〔upon〕 ～'})
    assert result['found_phrases'] == ['act on 〔upon〕 ～']
    assert 'advice' in result['unknown_words']


def test_longest_overlap_and_repetitions():
    result = analyze_text('She took care of him and took care of her.', set(), {'take care', 'take care of'})
    assert result['found_phrases'] == ['take care of']
    assert result['phrase_frequency'] == {'take care of': 2}
    assert len(result['phrase_matches']) == 2
    assert result['covered_count'] == 4


def test_literal_sentence_boundary():
    assert analyze_text('Take care. Of them.', set(), {'take care of'})['found_phrases'] == []


def test_unsupported_is_explicit_not_a_wildcard():
    result = analyze_text('She said that she was ready.', set(), {'say wh-...'})
    assert result['found_phrases'] == []
    assert result['phrase_support']['say wh-...']['status'] == 'unsupported'
    assert result['phrase_support']['say wh-...']['reason']


def test_ambiguous_alternative_requires_review():
    assert not compile_phrase('hold a sign 〔a large board〕 near ～', nlp).variants


@pytest.mark.parametrize('text', ['I pointed out that she was ready.', 'I pointed out that the students were ready.'])
def test_clause_slot(text):
    assert analyze_text(text, set(), {'point out that ...'})['found_phrases'] == ['point out that ...']


@pytest.mark.parametrize('text', ['I pointed out that book.', 'I pointed out. That student was ready.'])
def test_clause_slot_rejects_noun_or_other_sentence(text):
    assert analyze_text(text, set(), {'point out that ...'})['found_phrases'] == []


def test_literal_do_is_not_an_infinitive_slot():
    assert analyze_text('They did him harm.', set(), {'do A harm'})['found_phrases'] == ['do A harm']


def test_infinitive_slot():
    assert analyze_text('She was afraid to read the letter.', set(), {'be afraid to do'})['found_phrases'] == ['be afraid to do']


def test_gerund_slot():
    assert analyze_text('She went on reading the letter.', set(), {'go on ...ing'})['found_phrases'] == ['go on ...ing']


def test_noun_after_fixed_determiner():
    assert analyze_text('Many a student asked for help.', set(), {'many a ～'})['found_phrases'] == ['many a ～']


def test_preposition_ellipsis_is_an_object():
    assert analyze_text('She helped the student with the letter.', set(), {'help ～ with ...'})['found_phrases'] == ['help ～ with ...']


def test_fixed_pronouns_use_actual_case():
    assert analyze_text('This is between you and me.', set(), {'between you and me'})['found_phrases'] == ['between you and me']


def test_api_actual_spans_and_sources(isolated_test_data):
    book_id = isolated_test_data['phrase_book_id']
    conn = connection.get_connection()
    try:
        with conn:
            phrase_id = conn.execute('INSERT INTO phrases(phrase) VALUES (?)', ("change one's mind",)).lastrowid
            conn.execute('INSERT INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)', (book_id, phrase_id))
    finally:
        conn.close()
    text = 'I changed my mind. She changed her mind.'
    response = TestClient(app).post('/analyze', json={
        'text': text, 'vocab_book_ids': [], 'phrase_book_ids': [book_id],
    })
    assert response.status_code == 200
    data = response.json()
    assert data['phrase_frequency'] == {"change one's mind": 2}
    assert len(data['phrase_sources']["change one's mind"]) == 1
    assert [match['text'] for match in data['phrase_matches']] == ['changed my mind', 'changed her mind']
    assert data['phrase_support']["change one's mind"]['status'] == 'rule_available'


def test_independent_longer_passage():
    # A composed passage, not an admission-exam accuracy benchmark.
    text = ('At first, the teacher changed her mind about the trip. '
            'Later, a student gave the younger teacher a hand with the bags. '
            'The teacher changed the timetable, and the student read a book.')
    result = analyze_text(text, set(), {"change one's mind", 'give A a hand'})
    assert result['phrase_frequency'] == {"change one's mind": 1, 'give A a hand': 1}
    assert len(result['phrase_matches']) == 2
