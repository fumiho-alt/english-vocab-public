"""Explicit editorial interpretations of textbook notation.

These are matching alternatives, not human-reviewed accuracy claims. Person and
place roles constrain identity; matching is lexical/syntactic, not word meaning.
"""
ADDITIONAL_VARIANTS = {
    'a piece of＋不可算名詞': ['a piece of {MASS_NOUN}'],
    'make certain (that... 〔of ～ ; wh-...〕)': [
        'make certain', 'make certain that ...', 'make certain ...',
        'make certain of ～', 'make certain {WH_CLAUSE}',
    ],
    'make sure （that ...〔of ～ ; wh- ...〕）': [
        'make sure', 'make sure that ...', 'make sure ...',
        'make sure of ～', 'make sure {WH_CLAUSE}',
    ],
    '(on (the) one hand ～,) on the other hand ...': [
        'on the other hand ({COMMA}) {SEGMENT_CLAUSE}',
        'on (the) one hand ({COMMA}) {SEGMENT_CLAUSE} {SEP} on the other hand ({COMMA}) {SEGMENT_CLAUSE}',
    ],
    'all the 比較級 (...)': ['all the {COMPARATIVE}'],
    '～ one thing, ... another': ['{CLAUSE_PREFIX} one thing {SEP} {CLAUSE_PREFIX} another'],
    'the number of ～ （複数形）': ['the number of {PLURAL_NOUN}'],
    'for one thing ～ (, for another ...)': [
        'for one thing ({COMMA}) {SEGMENT_CLAUSE}',
        'for one thing ({COMMA}) {SEGMENT_CLAUSE} {SEP} for another ({COMMA}) {SEGMENT_CLAUSE}',
    ],
    'drop in (on 人 ; at 場所)': ['drop in', 'drop in on {PERSON_NOUN}', 'drop in at {PLACE_NOUN}'],
    'regard A as B': ['regard A as {PREDICATE_COMPLEMENT}', 'be regarded as {PREDICATE_COMPLEMENT}'],
}

TYPED_SLOTS = {
    '{MASS_NOUN}': 'mass_noun', '{PLURAL_NOUN}': 'plural_noun',
    '{PERSON_NOUN}': 'person_noun', '{PLACE_NOUN}': 'place_noun',
    '{WH_CLAUSE}': 'wh_clause', '{COMPARATIVE}': 'comparative',
    '{SEGMENT_CLAUSE}': 'segment_clause', '{CLAUSE_PREFIX}': 'clause_prefix',
    '{COMMA}': 'comma', '{SEP}': 'separator',
    '{PREDICATE_COMPLEMENT}': 'predicate_complement',
}

# Reviewed count-noun flexibility. The shared matcher checks number,
# determiner agreement and attached modifiers; other idioms are unchanged.
FLEXIBLE_FIXED_NOUNS = {
    'take a break': {'break'},
}

MODIFIED_FIXED_NOUNS = {
    'take care of ～': {'care'},
    'play a part 〔role〕 in ～': {'part', 'role'},
}


# Scope: textbook 'at times' (sometimes) and 'in the way' (obstructing).
# Preserve these fixed forms rather than applying a restriction to all idioms.
# Other entries retain their existing inflection and modifier behavior.
FIXED_FORM_POLICIES = {
    'at times': {'exact_surface': True, 'allow_gaps': False},
    "in the way 〔in one's way〕": {'allow_gaps': False},
}


# Optional private pattern data (not included in the public repository).
# Missing Japanese meanings are not invented or copied from other books.
import json as _json
from pathlib import Path as _Path
# The textbook-derived pattern file is private and not included in the public repository.
_TARGET_FILE = _Path(__file__).with_name('target1000_patterns.json')
_TARGET_ENTRIES = _json.loads(_TARGET_FILE.read_text()) if _TARGET_FILE.exists() else {}
for _entry in _TARGET_ENTRIES.values():
    ADDITIONAL_VARIANTS.setdefault(_entry['label'], _entry['forms'])
# General idiom notations needed by the public tests when the private file is absent.
for _label, _forms in {
    '(all/just) the same': ['(all 〔just〕) the same'],
    'speaking/talking of ～': ['speaking 〔talking〕 of ～'],
    'generally speaking': ['generally speaking'],
}.items():
    ADDITIONAL_VARIANTS.setdefault(_label, _forms)
for _number, _noun in [('517', 'effort'), ('523', 'chance'), ('526', 'risk')]:
    if _number in _TARGET_ENTRIES:
        FLEXIBLE_FIXED_NOUNS[_TARGET_ENTRIES[_number]['label']] = {_noun}

# Reusable grammatical roles, not a per-expression search function.
TYPED_SLOTS.update({'{DEGREE_PHRASE}': 'degree_phrase', '{SUBJECT_PRONOUN}': 'subject_pronoun'})


# Textbook notation roles and reviewed structural constraints.
TYPED_SLOTS.update({'{NOUN_PREFIX}': 'noun_prefix', '{COORDINAND}': 'coordinand'})
ADDITIONAL_VARIANTS.update({
    'to ～ extent/degree': ['to {NOUN_PREFIX} extent', 'to {NOUN_PREFIX} degree'],
    'not only A but (also) B': ['not only {COORDINAND} but (also) {COORDINAND}'],
})
FIXED_FORM_POLICIES['in a way'] = {'allow_gaps': False, 'exact_surface': True}
CANDIDATE_POLICIES = {
    '(all/just) the same': ('exclude_nominal_or_predicative_adverb',),
    'so far': ('exclude_explicit_spatial_degree',),
}
