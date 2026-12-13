"""Frozen AI-authored development cases; not independent accuracy."""
import pytest
from analyze import nlp, analyze_text
from phrase_slots import noun_candidates
from phrase_patterns import find_phrase_matches

PARTITIVES = [
    ('most of the chores', 'She dealt with most of the chores.'),
    ('most of them', 'She dealt with most of them.'),
    ('some of the work', 'She dealt with some of the work.'),
    ('all of my students', 'I listened to all of my students.'),
    ('many of the old books', 'She looked at many of the old books.'),
    ('each of the students', 'We spoke to each of the students.'),
    ('both of us', 'They depend on both of us.'),
    ('none of the answers', 'He agreed with none of the answers.'),
    ('half of the cake', 'They ate half of the cake.'),
    ('three of the old books', 'She looked at three of the old books.'),
    ('a few of the children', 'She looked after a few of the children.'),
    ('one of the best options', 'We considered one of the best options.'),
    ('some of the people who called', 'We spoke to some of the people who called.'),
]

POSITIVES = [
    ('be responsible for ～', 'Women are still responsible for the chores.', 'are still responsible for the chores'),
    ('be responsible for ～', 'Women are responsible for most of the chores.', 'are responsible for most of the chores'),
    ('be responsible for ～', 'Most busy students are still responsible for most of the chores in their rooms.', 'are still responsible for most of the chores'),
    ('be interested in ～', 'She is still interested in most of the books.', 'is still interested in most of the books'),
    ('be proud of ～', 'They are already proud of some of their students.', 'are already proud of some of their students'),
    ('be aware of ～', 'She is not aware of any of the risks.', 'is not aware of any of the risks'),
    ('be likely to do', 'The plan is still likely to work.', 'is still likely to work'),
    ('be able to do', 'She is not able to lift the box.', 'is not able to lift the box'),
    ('be willing to do', 'They are still willing to help.', 'are still willing to help'),
    ('tend to do', 'They tend not to climb the career ladder.', 'tend not to climb the career ladder'),
    ('manage to do', 'She managed not to wake the baby.', 'managed not to wake the baby'),
    ('decide to do', 'They decided never to return.', 'decided never to return'),
    ('listen to ～', 'They listened to most of them.', 'listened to most of them'),
    ('depend on ～', 'They depend on all of us.', 'depend on all of us'),
    ('take care of ～', 'She took care of some of the children.', 'took care of some of the children'),
    ('account for ～', 'These jobs account for most of the growth.', 'account for most of the growth'),
]

NEGATIVES = [
    ('be responsible for ～', 'Women are still working for responsible managers.'),
    ('be interested in ～', 'She is still working in an interested group.'),
    ('be responsible for ～', 'Women are still. Responsible workers care for the chores.'),
    ('be responsible for ～', 'Women are not certain that workers are responsible.'),
    ('tend to do', 'They tend the garden, not to please him but to help her.'),
    ('depend on ～', 'They depend on. Most of us disagree.'),
    ('listen to ～', 'They listened to most. Of the books, two were lost.'),
]

@pytest.fixture(scope='module')
def parsed():
    texts = list(dict.fromkeys([text for _,text in PARTITIVES] +
                              [text for _,text,_ in POSITIVES] + [text for _,text in NEGATIVES]))
    return dict(zip(texts,nlp.pipe(texts,batch_size=8)))

@pytest.mark.parametrize('expression,text',PARTITIVES)
def test_partitive_candidates(expression,text,parsed):
    doc=parsed[text]
    found={doc[start:end].text for start,ends in noun_candidates(doc).items() for end in ends}
    assert expression in found
    assert all('.' not in doc[start:end].text for start,ends in noun_candidates(doc).items() for end in ends)

@pytest.mark.parametrize('phrase,text,expected',POSITIVES)
def test_shared_grammar_transfers_to_other_templates(phrase,text,expected,parsed):
    matches,_=find_phrase_matches(parsed[text],{phrase},nlp)
    assert expected in [m['text'] for m in matches]
    for match in matches:
        assert text[match['start_char']:match['end_char']]==match['text']
        for index in match['fixed_doc_indexes']:
            assert parsed[text][index].lower_ not in {'still','already','not','never','most','some','any'}

@pytest.mark.parametrize('phrase,text',NEGATIVES)
def test_no_unrelated_predicate_or_sentence_crossing(phrase,text,parsed):
    matches,_=find_phrase_matches(parsed[text],{phrase},nlp)
    assert matches==[]


def test_coverage_only_counts_fixed_words():
    text='Women are still responsible for most of the chores.'
    doc=nlp(text)
    result=analyze_text(text,set(),{'be responsible for ～'},doc=doc)
    assert result['found_phrases']==['be responsible for ～']
    assert result['covered_count']==1
    assert [result['lemma_tokens'][i] for i in result['used_indexes']]==['be','responsible','for']
