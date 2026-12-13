"""Focused regressions for two authorized fixes; AI-authored, human review pending.
Existing frozen expectations and 850-item review files are never changed.
"""
import pytest
from fastapi.testclient import TestClient
from analyze import analyze_text
from app.database import connection
from app.main import app


def assert_occurrence(result, text, phrase, span):
    start = text.index(span)
    assert result['phrase_matches'] == [
        {'phrase': phrase, 'text': span, 'start_char': start, 'end_char': start + len(span)}
    ]
    assert result['phrase_frequency'] == {phrase: 1}


@pytest.mark.parametrize('text,span', [
    ('The inspector pointed out that the roof was leaking.', 'pointed out that the roof was leaking'),
    ('She pointed out that the report had been revised.', 'pointed out that the report had been revised'),
    ('She pointed out that the roof might leak.', 'pointed out that the roof might leak'),
])
def test_fix1_finite_auxiliary_clause(text, span):
    assert_occurrence(analyze_text(text, set(), {'point out that ...'}), text, 'point out that ...', span)


@pytest.mark.parametrize('text', [
    'The inspector pointed out that leaking roof.',
    'The inspector pointed out that book.',
    'The inspector pointed out. That roof was leaking.',
    # Deliberate nonfinite fragment: there is no finite auxiliary in this clause.
    'The inspector pointed out that the roof leaking.',
])
def test_fix1_reject_nonclauses_and_boundaries(text):
    result = analyze_text(text, set(), {'point out that ...'})
    assert result['phrase_matches'] == []
    assert result['phrase_frequency'] == {}


def test_fix1_other_finite_clause_pattern():
    text = 'She was convinced that the roof was leaking.'
    phrase = 'be convinced that ...'
    assert_occurrence(analyze_text(text, set(), {phrase}), text, phrase,
                      'was convinced that the roof was leaking')


def api_phrase(isolated_test_data, text, phrase):
    assert connection.DB_PATH == str(isolated_test_data['db_path'])
    with connection.get_connection() as c:
        pid = c.execute('INSERT INTO phrases(phrase,meaning) VALUES (?,?)',
                        (phrase, '架空・回帰用')).lastrowid
        c.execute('INSERT INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)',
                  (isolated_test_data['phrase_book_id'], pid))
        c.commit()
    response = TestClient(app).post('/analyze', json={
        'text': text, 'vocab_book_ids': [], 'phrase_book_ids': [isolated_test_data['phrase_book_id']],
    })
    assert response.status_code == 200
    return response.json()


def test_fix1_api_coverage_and_sources(isolated_test_data):
    text = 'The inspector pointed out that the roof was leaking.'
    phrase = 'point out that ...'
    result = api_phrase(isolated_test_data, text, phrase)
    assert_occurrence(result, text, phrase, 'pointed out that the roof was leaking')
    assert result['phrase_sources'][phrase] == [
        {'id': isolated_test_data['phrase_book_id'], 'name': 'Test Phrase Book'}]
    assert result['covered_count'] == 2
    assert result['target_count'] == 5
    assert result['coverage'] == 40.0
    assert result['unknown_word_frequency'] == {'inspector': 1, 'roof': 1, 'leak': 1}


@pytest.mark.parametrize('text,span', [
    ('We look forward to seeing our old friends.', 'look forward to seeing our old friends'),
    ('We looked forward to meeting the new teacher.', 'looked forward to meeting the new teacher'),
    ('We look forward to the summer holiday.', 'look forward to the summer holiday'),
])
def test_fix2_reviewed_prepositional_object(text, span):
    phrase = 'look forward to ～'
    assert_occurrence(analyze_text(text, set(), {phrase}), text, phrase, span)


@pytest.mark.parametrize('text', [
    # Deliberate bare-infinitive mismatch after prepositional to.
    'We look forward to see our old friends.',
    'We look forward to. Seeing our old friends is pleasant.',
    'We look forward, to seeing our old friends.',
    'We look forward through the window.',
])
def test_fix2_reject_wrong_verb_form_and_boundaries(text):
    assert analyze_text(text, set(), {'look forward to ～'})['phrase_matches'] == []


def test_fix2_other_noun_slots_stay_nouns():
    from analyze import nlp
    from phrase_patterns import compile_phrase
    for phrase in ['take care of ～', 'give A a hand', 'remind A of B']:
        kinds = [atom.kind for variant in compile_phrase(phrase, nlp).variants for atom in variant]
        assert 'noun' in kinds
        assert 'complement' not in kinds
    # A nonfinite action does not become a person merely by occupying A.
    assert analyze_text('She gave helping our friends a hand.', set(), {'give A a hand'})['phrase_matches'] == []


def test_fix2_frequency_not_book_count():
    phrase = 'look forward to ～'
    text = 'We look forward to seeing our friends. They look forward to meeting the teacher.'
    result = analyze_text(text, set(), {phrase})
    assert result['phrase_frequency'] == {phrase: 2}
    assert [m['text'] for m in result['phrase_matches']] == [
        'look forward to seeing our friends', 'look forward to meeting the teacher']


def test_fix2_api_coverage_and_sources(isolated_test_data):
    text = 'We look forward to seeing our old friends.'
    phrase = 'look forward to ～'
    result = api_phrase(isolated_test_data, text, phrase)
    assert_occurrence(result, text, phrase, 'look forward to seeing our old friends')
    assert result['phrase_sources'][phrase] == [
        {'id': isolated_test_data['phrase_book_id'], 'name': 'Test Phrase Book'}]
    assert result['target_count'] == 5
    assert result['covered_count'] == 2
    assert result['coverage'] == 40.0
    assert result['unknown_word_frequency'] == {'see': 1, 'old': 1, 'friend': 1}
