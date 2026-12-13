"""Official-list filtering is separate from textbook matching and coverage."""
import csv
import io
from copy import deepcopy
from fastapi.testclient import TestClient
from app.main import app
from app.services.basic_words import BASIC_WORDS, SOURCE_NAME, filter_unknown_words


def test_filter_uses_frozen_official_list():
    # The public repository ships a small demo list; the size check applies to the private official list.
    if 'Demo' not in SOURCE_NAME:
        assert len(BASIC_WORDS) >= 1643
    assert {'dog', 'child', 'already', 'as'} <= BASIC_WORDS
    assert 'quasar' not in BASIC_WORDS


def test_filter_keeps_coverage_phrases_and_other_words():
    original = {'unknown_words':['dog','quasar'], 'unknown_word_frequency':{'dog':2,'quasar':1},
                'word_sources':{'dog':[],'quasar':[],'run':[{'id':1,'name':'demo'}]},
                'coverage':50.0,'covered_count':2,'target_count':4,
                'found_phrases':['take care of'], 'phrase_frequency':{'take care of':1},
                'expected_word_frequency':{'run':1}}
    result = filter_unknown_words(deepcopy(original),True)
    assert result['unknown_words'] == ['quasar']
    assert result['unknown_word_frequency'] == {'quasar':1}
    assert result['basic_word_filter']['excluded_word_frequency'] == {'dog':2}
    assert 'dog' not in result['word_sources']
    for key in ['coverage','covered_count','target_count','found_phrases','phrase_frequency','expected_word_frequency']:
        assert result[key] == original[key]
    assert filter_unknown_words(deepcopy(original),False) == original


def test_api_toggle_and_csv_agree(isolated_test_data):
    body={'text':'The dog saw a quasar.', 'vocab_book_ids':[isolated_test_data['vocab_book_id']], 'phrase_book_ids':[]}
    with TestClient(app) as client:
        raw=client.post('/analyze',json=body).json()
        body['exclude_basic_words']=True
        response=client.post('/analyze',json=body)
        assert response.status_code==200,response.text
        data=response.json()
        assert 'dog' in raw['unknown_words'] and 'dog' not in data['unknown_words']
        assert 'quasar' in data['unknown_words']
        assert data['basic_word_filter']['excluded_word_frequency']['dog']==1
        for key in ['coverage','covered_count','target_count','phrase_matches','phrase_frequency','vocab_book_coverages']:
            assert raw[key]==data[key]
        exported=client.post('/analyze/csv',json=body)
        assert exported.status_code==200
        rows=list(csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig'))))
        assert {r['expression'] for r in rows if r['type']=='unknown_word'}==set(data['unknown_words'])
        body['exclude_basic_words']=False
        restored=client.post('/analyze',json=body).json()
        assert restored['unknown_word_frequency']==raw['unknown_word_frequency']
        assert 'basic_word_filter' not in restored


def test_filter_empty_unknown_words():
    data={'unknown_words':[],'unknown_word_frequency':{},'word_sources':{}}
    assert filter_unknown_words(data,True)['basic_word_filter']['excluded_word_frequency']=={}


def test_supplement_reduces_basic_words_but_keeps_advanced_candidates():
    assert {'average', 'either', 'might', 'buying', 'washing'} <= BASIC_WORDS
    assert not ({'productivity', 'surgeon', 'qualification', 'quasar'} & BASIC_WORDS)
