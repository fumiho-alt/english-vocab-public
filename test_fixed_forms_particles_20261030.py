"""Positive/negative pairs for fixed participles and non-skippable particles.
AI-authored development checks; these do not establish independent accuracy.
"""
import pytest
from analyze import nlp
from phrase_patterns import find_phrase_matches

CASES = [
    ('speaking/talking of ～','Speaking of holidays, have you booked a trip?',True),
    ('speaking/talking of ～','Talking of travel, I should renew my passport.',True),
    ('speaking/talking of ～','She was speaking of the problem.',True),
    ('speaking/talking of ～','They are talking of a plan.',True),
    ('speaking/talking of ～','It is not right to talk of the plan as finished.',False),
    ('speaking/talking of ～','They speak of their travels.',False),
    ('speaking/talking of ～','She spoke of the problem.',False),
    ('speaking/talking of ～','They talked of their childhood.',False),
    ('speaking/talking of ～','He talks of a new plan.',False),
    ('generally speaking','Generally speaking, the plan works.',True),
    ('objectively speaking','Objectively speaking, the plan is safe.',True),
    ('seeing that ...','Seeing that she was tired, we left.',True),
    ('seeing that ...','I see that she is tired.',False),
    ('seeing that ...','I saw that she was tired.',False),
    ('go by ～','We go by the rules.',True),
    ('go by ～','We went strictly by the rules.',True),
    ('go by ～','They go mainly by the evidence.',True),
    ('go by ～','The rate has gone down by 12 points.',False),
    ('go by ～','Prices have gone up by ten percent.',False),
    ('go by ～','Prices went down by five percent.',False),
    ('go down by ～','Prices have gone down by ten percent.',True),
    ('go up by ～','Prices went up by five percent.',True),
    ('go with ～','The shoes go well with the dress.',True),
    ('look at ～','She looked carefully at the report.',True),
    ('pick up ～','She picked the book up.',True),
    ('be responsible for ～','They are still responsible for most of the chores.',True),
    ('tend to do','They tend not to climb the ladder.',True),
]

@pytest.fixture(scope='module')
def parsed():
    texts=list(dict.fromkeys(text for _,text,_ in CASES))
    return dict(zip(texts,nlp.pipe(texts,batch_size=8)))

@pytest.mark.parametrize('phrase,text,wanted',CASES)
def test_fixed_form_and_particle_pairs(phrase,text,wanted,parsed):
    matches,_=find_phrase_matches(parsed[text],{phrase},nlp)
    assert bool(matches)==wanted, [m['text'] for m in matches]
    for match in matches:
        assert text[match['start_char']:match['end_char']]==match['text']


def test_protected_particle_does_not_suppress_longer_expression(parsed):
    text='Prices have gone down by ten percent.'
    matches,_=find_phrase_matches(parsed[text],{'go by ～','go down by ～'},nlp)
    assert [m['phrase'] for m in matches]==['go down by ～']
