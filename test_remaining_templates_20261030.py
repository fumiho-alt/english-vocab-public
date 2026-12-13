"""Frozen AI-authored positive/negative pairs, not independent accuracy."""
import pytest
from analyze import nlp
from phrase_patterns import find_phrase_matches

CASES = [
('to ～ extent/degree','To some extent, she was right.',True),
('to ～ extent/degree','It worked to a certain extent.',True),
('to ～ extent/degree','It worked to a considerable extent.',True),
('to ～ extent/degree','We agree to a very large degree.',True),
('to ～ extent/degree','We agree to this extent.',True),
('to ～ extent/degree','We agree to an extent.',True),
('to ～ extent/degree','We went to school. The extent was unclear.',False),
('to ～ extent/degree','She went to the office to discuss the extent.',False),
('to ～ extent/degree','We agree to a certain plan about the extent.',False),
('not only A but (also) B','Not only teachers but also students attended.',True),
('not only A but (also) B','She is not only kind but also patient.',True),
('not only A but (also) B','She not only teaches but also writes.',True),
('not only A but (also) B','She has not only taught children but has also written books.',True),
('not only A but (also) B','The new policy has not only added more jobs than the old plan but has also given more help than either tax cuts or new loans.',True),
('not only A but (also) B','She is not only kind but patient.',True),
('not only A but (also) B','She not only teaches. But her brother writes.',False),
('not only A but (also) B','She is not the only teacher, but he is a student.',False),
('not only A but (also) B','She teaches only children, but also writes books.',False),
('(all/just) the same','It was raining, but we went out all the same.',True),
('(all/just) the same','All the same, she decided to go.',True),
('(all/just) the same','I like him just the same.',True),
('(all/just) the same','They are paid less for the same jobs.',False),
('(all/just) the same','They do just the same jobs.',False),
('(all/just) the same','They are all the same.',False),
('(all/just) the same','Her answer remained the same.',False),
('so far','So far, the plan has worked.',True),
('so far','The plan has so far worked well.',True),
('so far','So far the weather has been good.',True),
('so far','They tend not to climb so far up the career ladder.',False),
('so far','The village is so far away.',False),
('so far','We are so far ahead of the others.',False),
('so far','He went so far down the road.',False),
('in a way','In a way, she was right.',True),
('in a way','She was right in a way.',True),
('in a way','Analyze the growth in a different way.',False),
('in a way','She solved it in a certain way.',False),
('in a way','They spoke in a strange way.',False),
('under {NOUN_PREFIX} pressure','They worked under severe pressure.',True),
('under {NOUN_PREFIX} pressure','They worked under a very heavy pressure.',True),
('both {COORDINAND} and {COORDINAND}','She is both kind and patient.',True),
('either {COORDINAND} or {COORDINAND}','Either teachers or students will attend.',True),
]

@pytest.fixture(scope='module')
def parsed():
    texts=list(dict.fromkeys(text for _,text,_ in CASES))
    return dict(zip(texts,nlp.pipe(texts,batch_size=8)))

@pytest.mark.parametrize('phrase,text,wanted',CASES)
def test_remaining_template_pairs(phrase,text,wanted,parsed):
    matches,_=find_phrase_matches(parsed[text],{phrase},nlp)
    assert bool(matches)==wanted,[m['text'] for m in matches]
    for match in matches:
        assert text[match['start_char']:match['end_char']]==match['text']


def test_prefix_does_not_count_modifiers_as_fixed(parsed):
    text='It worked to a certain extent.'
    matches,_=find_phrase_matches(parsed[text],{'to ～ extent/degree'},nlp)
    assert len(matches)==1
    assert [parsed[text][i].lower_ for i in matches[0]['fixed_doc_indexes']]==['to','extent']


def test_parallel_has_auxiliary_gap_and_counts_also(parsed):
    text='She has not only taught children but has also written books.'
    matches,_=find_phrase_matches(parsed[text],{'not only A but (also) B'},nlp)
    assert len(matches)==1
    assert [parsed[text][i].lower_ for i in matches[0]['fixed_doc_indexes']]==['not','only','but','also']


def test_unrelated_make_it_constraint_remains_opt_in(monkeypatch):
    monkeypatch.setenv('PHRASE_CANDIDATE_CHECKS','0')
    matches,_=find_phrase_matches(nlp('They made it safe and sound.'),{'make it'},nlp)
    assert matches
