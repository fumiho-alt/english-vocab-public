"""Fixed textbook forms and preservation of unrelated valid modifiers."""
import pytest
from analyze import nlp
from phrase_patterns import find_phrase_matches, expression_key, compile_phrase

CASES = [{'phrase': 'at times', 'text': 'She feels lonely at times.', 'expected': True},
 {'phrase': 'at times', 'text': 'At times, the work is difficult.', 'expected': True},
 {'phrase': 'at times', 'text': 'It happened at the time.', 'expected': False},
 {'phrase': 'at times', 'text': 'Progress could stop at any time.', 'expected': False},
 {'phrase': 'at times', 'text': 'You must be ready at all times.', 'expected': False},
 {'phrase': 'at times', 'text': 'They met at different times.', 'expected': False},
 {'phrase': "in the way 〔in one's way〕", 'text': 'The chair is in the way.', 'expected': True},
 {'phrase': "in the way 〔in one's way〕", 'text': 'The chair is in my way.', 'expected': True},
 {'phrase': "in the way 〔in one's way〕",
  'text': 'Please move; you are in his way.',
  'expected': True},
 {'phrase': "in the way 〔in one's way〕",
  'text': 'The chair is right in the way.',
  'expected': True},
 {'phrase': "in the way 〔in one's way〕",
  'text': 'They did it in the same way.',
  'expected': False},
 {'phrase': "in the way 〔in one's way〕",
  'text': 'She solved it in her own way.',
  'expected': False},
 {'phrase': "in the way 〔in one's way〕",
  'text': 'He explained it in a different way.',
  'expected': False},
 {'phrase': 'with care', 'text': 'She handled the vase with great care.', 'expected': True},
 {'phrase': 'at (the) most',
  'text': 'It can carry three people at the very most.',
  'expected': True},
 {'phrase': 'on occasion(s)', 'text': 'It failed on several occasions.', 'expected': True},
 {'phrase': 'in fact', 'text': 'She is in actual fact right.', 'expected': True},
 {'phrase': 'under control',
  'text': 'The city was under the control of the army.',
  'expected': True},
 {'phrase': 'in some ways', 'text': 'They are similar in some way.', 'expected': True},
 {'phrase': 'take care of ～',
  'text': 'She took great care of the children.',
  'expected': True},
 {'phrase': 'look at ～', 'text': 'She looked carefully at the painting.', 'expected': True},
 {'phrase': 'depend on ～', 'text': 'It depends entirely on the weather.', 'expected': True},
 {'phrase': 'make it', 'text': 'We made it safe and sound.', 'expected': True},
 {'phrase': 'make it', 'text': 'They made it alive.', 'expected': True}]

@pytest.mark.parametrize('case', CASES, ids=[f'fixed-policy-{i}' for i in range(len(CASES))])
def test_fixed_form_policy(case, monkeypatch):
    monkeypatch.setenv('PHRASE_GAP_LIMIT', '8')
    monkeypatch.setenv('PHRASE_CANDIDATE_CHECKS', '0')
    matches, _ = find_phrase_matches(nlp(case['text']), {case['phrase']}, nlp)
    assert bool(matches) == case['expected']


def test_fixed_form_constraints_are_part_of_identity():
    # An unconstrained alias must not silently inherit/bypass a constrained rule.
    assert compile_phrase('at times', nlp).variants == compile_phrase('at times ', nlp).variants
    assert expression_key('at times', nlp) != expression_key('at times ', nlp)
    assert expression_key('depend on A', nlp) == expression_key('depend on ～', nlp)
