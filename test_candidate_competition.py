"""Frozen natural variants for competing expression anchors; AI provisional."""
import pytest
from analyze import nlp
from phrase_patterns import find_phrase_matches

CASES = [
    ("Please go ahead with the presentation.", ["go ahead"]),
    ("She went ahead with the plan.", ["go ahead"]),
    ("They can go ahead with the work.", ["go ahead"]),
    ("Please go right ahead with the presentation.", ["go ahead"]),
    ("The shoes go well with the dress.", ["go with ～"]),
    ("He will go with her.", ["go with ～"]),
    ("Please go ahead. The shoes go with the dress.", ["go ahead", "go with ～"]),
]

@pytest.mark.parametrize("text,expected", CASES)
def test_preserve_registered_fixed_anchor(text, expected, monkeypatch):
    monkeypatch.setenv("PHRASE_GAP_LIMIT", "8")
    matches, _ = find_phrase_matches(nlp(text), {"go ahead", "go with ～"}, nlp)
    assert [m["phrase"] for m in matches] == expected


def test_normal_mode_does_not_gain_gap_candidates(monkeypatch):
    monkeypatch.setenv("PHRASE_GAP_LIMIT", "0")
    matches, _ = find_phrase_matches(nlp("Please go ahead with the plan."),
                                    {"go ahead", "go with ～"}, nlp)
    assert [m["phrase"] for m in matches] == ["go ahead"]



# Approved 2026-10-28 policy: spans may overlap, fixed token positions may not.
# AI-authored development regressions; not independent human-gold accuracy.
OVERLAP_CASES = [
    (
        'It turns out that far from being a harmless habit, snacking can hurt people.',
        {'it turns out that ...', 'far from ～'},
        [
            ('it turns out that ...', 'It turns out that far from being a harmless habit, snacking can hurt people'),
            ('far from ～', 'far from being a harmless habit'),
        ],
    ),
    (
        'They present us with the opportunity to take regular breaks.',
        {'present A with B', 'take a break'},
        [
            ('present A with B', 'present us with the opportunity to take regular breaks'),
            ('take a break', 'take regular breaks'),
        ],
    ),
    (
        'Please take care of the children.',
        {'take care of', 'take care of ～'},
        [('take care of ～', 'take care of the children')],
    ),
    (
        'I took care of my dog and took care of my cat.',
        {'take care of', 'take care of ～'},
        [('take care of ～', 'took care of my dog'), ('take care of ～', 'took care of my cat')],
    ),
    (
        'They take a break and later take regular breaks.',
        {'take a break'},
        [('take a break', 'take a break'), ('take a break', 'take regular breaks')],
    ),
]


@pytest.fixture(scope='module')
def parsed_overlap_cases():
    texts = list(dict.fromkeys(text for text, _, _ in OVERLAP_CASES))
    return dict(zip(texts, nlp.pipe(texts, batch_size=8)))


@pytest.mark.parametrize('text,phrases,expected', OVERLAP_CASES)
def test_fixed_position_overlap_policy(text, phrases, expected, parsed_overlap_cases):
    matches, _ = find_phrase_matches(parsed_overlap_cases[text], phrases, nlp)
    assert [(m['phrase'], m['text']) for m in matches] == expected
    occupied_fixed = set()
    for match in matches:
        fixed = set(match['fixed_doc_indexes'])
        assert fixed
        assert fixed.isdisjoint(occupied_fixed)
        occupied_fixed.update(fixed)
        assert text[match['start_char']:match['end_char']] == match['text']


@pytest.mark.parametrize('words,expected_covered,expected_rate', [
    (set(), 3, 37.5),
    ({'turn', 'far'}, 3, 37.5),
    ({'habit'}, 4, 50.0),
])
def test_nested_coverage_is_union(words, expected_covered, expected_rate, parsed_overlap_cases):
    from analyze import analyze_text
    text, phrases, _ = OVERLAP_CASES[0]
    result = analyze_text(text, words, phrases, doc=parsed_overlap_cases[text])
    assert result['found_phrases'] == sorted(phrases)
    assert result['phrase_frequency'] == {phrase: 1 for phrase in phrases}
    assert result['target_count'] == 8
    assert result['covered_count'] == expected_covered
    assert result['coverage'] == expected_rate
    assert len(result['used_indexes']) == len(set(result['used_indexes']))


def test_nested_modifiers_do_not_become_fixed_coverage(parsed_overlap_cases):
    from analyze import analyze_text
    text, phrases, _ = OVERLAP_CASES[1]
    result = analyze_text(text, set(), phrases, doc=parsed_overlap_cases[text])
    assert result['phrase_frequency'] == {phrase: 1 for phrase in phrases}
    assert result['target_count'] == 5
    assert result['covered_count'] == 3
    assert result['coverage'] == 60.0
    assert result['unknown_word_frequency'] == {'opportunity': 1, 'regular': 1}


def test_nested_phrases_api_sources_and_csv(isolated_test_data):
    import csv
    import io
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import connection
    text, phrases, expected = OVERLAP_CASES[1]
    with connection.get_connection() as conn:
        book_id = conn.execute("INSERT INTO phrase_books(name) VALUES (?)", ('Nested phrases',)).lastrowid
        for phrase in sorted(phrases):
            phrase_id = conn.execute('INSERT INTO phrases(phrase) VALUES (?)', (phrase,)).lastrowid
            conn.execute('INSERT INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)', (book_id, phrase_id))
        conn.commit()
    payload = {'text': text, 'vocab_book_ids': [], 'phrase_book_ids': [book_id]}
    with TestClient(app) as client:
        response = client.post('/analyze', json=payload)
        assert response.status_code == 200
        data = response.json()
        assert [(m['phrase'], m['text']) for m in data['phrase_matches']] == expected
        assert data['coverage'] == 60.0
        assert data['covered_count'] == 3
        assert data['target_count'] == 5
        assert data['phrase_book_coverages'] == [dict(id=book_id, name='Nested phrases', covered_count=3, coverage=60.0)]
        assert all(sources == [dict(id=book_id, name='Nested phrases')] for sources in data['phrase_sources'].values())
        response = client.post('/analyze/csv', json=payload)
        assert response.status_code == 200
        rows = list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
        assert {row['expression'] for row in rows if row['type'] == 'phrase'} == phrases
        overall = next(row for row in rows if row['type'] == 'overall')
        assert (overall['covered_count'], overall['target_count'], overall['coverage']) == ('3', '5', '60.0')
