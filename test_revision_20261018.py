"""Frozen synthetic development expectations, not independent accuracy labels."""
import pytest
from fastapi.testclient import TestClient
from analyze import analyze_text, nlp
from phrase_patterns import compile_phrase
from app.main import app
from app.database import connection

@pytest.mark.parametrize('text,phrase,span', [
 ('The delay was due to the types of food consumed.','due to ～','due to the types of food consumed'),
 ('They contain minerals such as copper, iron and magnesium.','such as ～','such as copper, iron and magnesium'),
 ('They depend on what the insect protein replaces.','depend on 〔upon〕 ～','depend on what the insect protein replaces'),
 ('They depend on which team wins.','depend on ～','depend on which team wins'),
 ('She gave the new volunteer, who looked lost, a hand.','give (人) a hand','gave the new volunteer, who looked lost, a hand'),
 ('She gave the teacher of the new students a hand.','give A a hand','gave the teacher of the new students a hand'),
 ('The meeting was cancelled because of the storm that damaged the school.','because of ～','because of the storm that damaged the school'),
 ('More than 2,000 people attended.','more than＋数量','More than 2,000'),
 ('They bought more than two hundred books.','more than＋数量','more than two hundred'),
])
def test_extended_slots(text,phrase,span):
    data=analyze_text(text,set(),{phrase})
    assert [m['text'] for m in data['phrase_matches']]==[span]
    m=data['phrase_matches'][0]
    assert text[m['start_char']:m['end_char']]==span

@pytest.mark.parametrize('text,phrase', [
 ('She is more than ready.','more than＋数量'),
 ('The delay was due to. The types changed.','due to ～'),
 ('She gave the teacher advice and later waved a hand.','give A a hand'),
 ('They depend on. What happens next?','depend on ～'),
 ('Each time the wedding rings, we leave.','each time ...'),
])
def test_slot_negative_boundaries(text,phrase):
    assert analyze_text(text,set(),{phrase})['phrase_matches']==[]

@pytest.mark.parametrize('text,span', [
 ('Each time the school bell rings, the students leave.','Each time the school bell rings'),
 ('Each time the old school bell rings, the students leave.','Each time the old school bell rings'),
 ('Each time the school bells ring, the students leave.','Each time the school bells ring'),
 ('Each time the wedding rings are cleaned, they shine.','Each time the wedding rings are cleaned'),
])
def test_temporal_variants(text,span):
    assert [m['text'] for m in analyze_text(text,set(),{'each time ...'})['phrase_matches']]==[span]


def test_alias_sources_repetition_and_coverage(isolated_test_data):
    # Different source spellings, exactly two occurrences, unselected book excluded.
    aliases=['depend on ～','depend on A','depend upon ～']
    bids=[]
    with connection.get_connection() as db:
        for idx,label in enumerate(aliases):
            bid=db.execute('INSERT INTO phrase_books(name) VALUES (?)',(f'Synthetic alias book {idx}',)).lastrowid
            pid=db.execute('INSERT INTO phrases(phrase) VALUES (?)',(label,)).lastrowid
            db.execute('INSERT INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)',(bid,pid))
            bids.append(bid)
    text='They depend on the teacher. They depend on the teacher.'
    data=TestClient(app).post('/analyze',json={'text':text,'vocab_book_ids':[],'phrase_book_ids':bids}).json()
    assert len(data['found_phrases'])==1
    label=data['found_phrases'][0]
    assert data['phrase_frequency']=={label:2}
    assert len(data['phrase_matches'])==2
    assert [b['id'] for b in data['phrase_sources'][label]]==bids[:2]
    assert data['covered_count']==2
    assert data['target_count']==4
    assert [b['covered_count'] for b in data['phrase_book_coverages']]==[2,2,0]
    assert data['unknown_word_frequency']=={'teacher':2}


def test_whole_variant_identity_is_conservative():
    # A/B/～ share a generic NP slot. Different fixed anchors are not aliases.
    from phrase_patterns import expression_key
    assert expression_key('depend on A',nlp)==expression_key('depend on ～',nlp)
    assert expression_key('depend on ～',nlp)!=expression_key('depend upon ～',nlp)
    assert expression_key('look forward to ～',nlp)!=expression_key('look forward to A',nlp)
    assert expression_key('say wh-...',nlp)!=expression_key('tell wh-...',nlp)


def test_literal_overlap_policy_is_preserved():
    result=analyze_text('She took care of him twice.',set(),{'take care','take care of'})
    assert result['phrase_frequency']=={'take care of':1}
