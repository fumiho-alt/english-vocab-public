"""Conservative textbook templates; unsupported notation is never a wildcard.

Compiled means a rule exists, not that an entry has passed real-text validation.
Only fixed words count toward textbook coverage; A/B/object fillers do not.
"""
from dataclasses import dataclass
from phrase_candidate_checks import candidate_allowed
from functools import lru_cache
import re
import os
from phrase_slots import (noun_candidates, quantity_ends, typed_noun_ends,
                          adjective_ends, comparative_ends, segment_clause_ends,
                          gerund_ends, prepositional_gerund_ends, clause_content_end, noun_prefix_ends, coordinand_ends)
from phrase_metadata import (ADDITIONAL_VARIANTS, TYPED_SLOTS, MODIFIED_FIXED_NOUNS,
                             FIXED_FORM_POLICIES, FLEXIBLE_FIXED_NOUNS, CANDIDATE_POLICIES)
from nlp_helpers import has_finite_predicate, token_lemma


@dataclass(frozen=True)
class Atom:
    kind: str
    value: str = ""
    surface: str = ""
    degree: str = ""
    verb_form: str = ""


@dataclass(frozen=True)
class CompiledPhrase:
    variants: tuple
    reason: str = ""


POSSESSIVES = {"my", "your", "his", "her", "its", "our", "their"}
REFLEXIVES = {
    "myself", "yourself", "himself", "herself", "itself",
    "ourselves", "yourselves", "themselves",
}

# Replacement scopes were checked individually against the local source.
# Keep the original label as the result key; these are matching variants only.
REVIEWED_VARIANTS = {
    'be cut out for 〔to be〕 ～': ['be cut out for ～', 'be cut out to be ～'],
    "keep an eye 〔one's eye(s)〕 on ～": ['keep an eye on ～', "keep one's eye(s) on ～"],
    'have an 〔a good〕 eye for ～': ['have an eye for ～', 'have a good eye for ～'],
    "of one's own accord 〔free will〕": ["of one's own accord", "of one's own free will"],
    "at the mercy of ～ 〔＝at one's mercy〕": ['at the mercy of ～', "at one's mercy"],
    "in the way 〔in one's way〕": ['in the way', "in one's way"],
    "on the part of ～ 〔on one's part〕": ['on the part of ～', "on one's part"],
    'give ～ a call 〔a ring〕': ['give ～ a call', 'give ～ a ring'],
    'give out （～）': ['give out', 'give out ～'],
    'do ～ harm 〔damage〕 ／do harm 〔damage〕 to ～': ['do ～ harm', 'do ～ damage', 'do harm to ～', 'do damage to ～'],
    'bring ～ to an end 〔a close〕': ['bring ～ to an end', 'bring ～ to a close'],
    'go on ...ing 〔with ～〕': ['go on ...ing', 'go on with ～'],
    'to some 〔a certain〕 extent': ['to some extent', 'to a certain extent'],
    'do ～ good〔do good to ～〕': ['do ～ good', 'do good to ～'],
    'have an impact〔 effect；influence〕 on ～': ['have an impact on ～', 'have an effect on ～', 'have an influence on ～'],
    'be convinced that ... 〔of ～〕': ['be convinced that ...', 'be convinced of ～'],
    'give (人) a hand': ['give a hand', 'give A a hand'],
}


# Only this reviewed prepositional object slot accepts noun or gerund phrases.
# Other ～ and A/B/person slots keep their existing noun-only requirements.
REVIEWED_VARIANTS.update(ADDITIONAL_VARIANTS)

GERUND_OBJECT_PHRASES = {'look forward to ～'}

# Reviewed slot roles: do not change the meaning of every textbook ellipsis.
CLAUSE_SLOT_KINDS = {
    'How come ...?': 'attached_clause',
    'no longer ...': 'predicate',
    'each time ...': 'temporal_clause',
    '(it is) no wonder (that) ...': 'attached_clause',
}
MODIFIED_CARE_PHRASES = {'take care of ～'}
RELATIVE_OBJECT_PHRASES = {'give (人) a hand'}
# en_core_web_sm can label this finite verb NOUN/NNS with an advcl dependency.
# Keep the lexical repair explicit; do not reinterpret arbitrary plural nouns.
TEMPORAL_FINITE_REPAIRS = {'rings'}
FINITE_TAGS = {'VBD', 'VBP', 'VBZ', 'MD'}


_BATCHED_LITERALS = {}


def _literal_atom(token, nlp):
    degrees = token.morph.get('Degree')
    return Atom('literal', token_lemma(token, nlp), token.lower_,
                degrees[0] if len(degrees) == 1 else '',
                'VBG' if token.pos_ in {'VERB', 'AUX'} and token.tag_ == 'VBG' else '')


def _literal_matches(atom, token, nlp, exact_surface=False):
    """Keep lexical spelling and degree; lemma alone does not identify an idiom."""
    if token.is_punct:
        return False
    # An explicit fixed -ing verb is not a license for every tense sharing
    # its lemma. Ordinary base-form verb anchors still admit inflection.
    if atom.verb_form and token.tag_ != atom.verb_form:
        return False
    if atom.surface and token.lower_ == atom.surface:
        return True
    if exact_surface:
        return False
    if (atom.surface or atom.value) in {'a', 'an'} and token.lower_ in {'a', 'an'}:
        return True
    if token_lemma(token, nlp) not in {atom.value, atom.surface}:
        return False
    degrees = token.morph.get('Degree')
    degree = degrees[0] if len(degrees) == 1 else ''
    if (degree in {'Cmp', 'Sup'} or atom.degree in {'Cmp', 'Sup'}) and degree != atom.degree:
        return False
    return True


@lru_cache(maxsize=4096)
def _literal_atoms(piece, nlp):
    cached = _BATCHED_LITERALS.get((nlp, piece))
    if cached is not None:
        return cached
    return tuple(_literal_atom(token, nlp) for token in nlp(piece))


def _template_texts(phrase):
    texts = []
    for source in REVIEWED_VARIANTS.get(phrase, [phrase]):
        normalized = source.replace('’', "'").replace('（', '(').replace('）', ')').replace('；', ';')
        normalized = normalized.replace('for～', 'for ～').replace('B..', 'B')
        normalized = normalized.replace('＋数量', ' {QUANTITY}').replace('+数量', ' {QUANTITY}')
        texts.extend(_expand(normalized))
    return texts


def _prime_literal_atoms(phrases, nlp):
    # Hundreds of one-word transformer calls dominate the first analysis.
    # Batch only the same isolated words; matching semantics stay identical.
    pieces = set()
    for phrase in phrases:
        try:
            for text in _template_texts(phrase):
                pieces.update(piece for piece in text.split()
                              if re.fullmatch(r"[A-Za-z]+(?:'[A-Za-z]+)?", piece)
                              and piece not in {"A", "B", "C", "one's", "oneself"})
        except ValueError:
            continue
    missing = sorted(piece for piece in pieces if (nlp, piece) not in _BATCHED_LITERALS)
    for piece, doc in zip(missing, nlp.pipe(missing, batch_size=128)):
        _BATCHED_LITERALS[nlp, piece] = tuple(_literal_atom(token, nlp) for token in doc)



def _expand(text):
    """Parentheses are optional; single-token brackets replace the previous atom.

Multiword/nested alternatives need explicit editorial review instead of guessing
how much of the preceding expression they replace.
"""
    match = re.search(r"\(([^()]*)\)|〔([^〔〕]*)〕", text)
    if not match:
        if any(c in text for c in "()〔〕"):
            raise ValueError("unbalanced or nested notation")
        return [text]
    before, after = text[:match.start()], text[match.end():]
    if match.group(1) is not None:
        content = match.group(1)
        if re.fullmatch(r"[A-Za-z]+", content) and before and before[-1].isalpha():
            # eye(s), toward(s): the suffix itself is optional.
            choices = [before + after, before + content + after]
        else:
            choices = [before + " " + after, before + " " + content + " " + after]
    else:
        alternatives = [x.strip() for x in match.group(2).split(";")]
        if any(not x or len(x.split()) != 1 for x in alternatives):
            raise ValueError("multiword alternative needs replacement-scope review")
        previous = re.search(r"\S+\s*$", before)
        if not previous:
            raise ValueError("alternative has no preceding expression")
        choices = [before + " " + after]
        choices += [before[:previous.start()] + x + " " + after for x in alternatives]
    expanded = []
    for choice in choices:
        expanded.extend(_expand(choice))
        if len(expanded) > 64:
            raise ValueError("too many alternatives")
    return expanded


def compile_phrase(phrase, nlp):
    # Cache belongs to a particular NLP model, so tests/model replacement cannot
    # accidentally reuse another model's lemmas.
    return _compile_cached(phrase, nlp)


@lru_cache(maxsize=4096)
def _compile_cached(phrase, nlp):
    try:
        texts = _template_texts(phrase)
        variants = []
        for text in texts:
            atoms = []
            for piece in text.split():
                if piece in TYPED_SLOTS:
                    atoms.append(Atom(TYPED_SLOTS[piece]))
                elif piece == "{QUANTITY}":
                    atoms.append(Atom("quantity"))
                elif piece == "one's":
                    atoms.append(Atom("possessive"))
                elif piece == "oneself":
                    atoms.append(Atom("reflexive"))
                elif piece in {"A", "B", "C", "～"}:
                    kind = 'complement' if piece == '～' and phrase in GERUND_OBJECT_PHRASES else 'noun'
                    if phrase in RELATIVE_OBJECT_PHRASES:
                        kind = 'relative_noun'
                    atoms.append(Atom(kind))
                elif piece == "...ing":
                    atoms.append(Atom("gerund"))
                elif piece in {'...', '...?'}:
                    # Ellipsis after these prepositions is an object/gerund,
                    # not an arbitrary finite clause (help A with ...).
                    kind = 'complement' if atoms and atoms[-1].value in {'with', 'for', 'of', 'in', 'on'} else 'clause'
                    kind = CLAUSE_SLOT_KINDS.get(phrase, kind)
                    atoms.append(Atom(kind))
                elif piece == "do" and atoms and atoms[-1].kind == 'literal' and atoms[-1].value == 'to':
                    atoms.append(Atom("infinitive"))
                elif re.fullmatch(r"[A-Za-z]+(?:'[A-Za-z]+)?", piece):
                    if piece in MODIFIED_FIXED_NOUNS.get(phrase, set()):
                        atoms.append(Atom('noun_modifiers', piece))
                    atoms.extend(_literal_atoms(piece, nlp))
                elif piece == "?":
                    continue
                else:
                    raise ValueError("unsupported notation: " + piece)
            for index, atom in enumerate(atoms):
                if atom.kind == 'noun_prefix':
                    if index + 1 >= len(atoms) or atoms[index + 1].kind != 'literal':
                        raise ValueError('noun prefix requires a following fixed noun')
                    atoms[index] = Atom('noun_prefix', atoms[index + 1].value)
            # Collapse only reviewed a/an + fixed noun pairs. This preserves
            # the shared search while number and modifiers are checked together.
            flexible = FLEXIBLE_FIXED_NOUNS.get(phrase, set())
            for index in range(len(atoms) - 1, 0, -1):
                if (atoms[index].kind == 'literal' and atoms[index].value in flexible
                        and atoms[index - 1].kind == 'literal'
                        and atoms[index - 1].value in {'a', 'an'}):
                    atoms[index - 1:index + 1] = [Atom('fixed_count_noun', atoms[index].value)]
            # Infer the complement role from A as B, rather than adding an
            # exception for each verb. Other A/B/prepositional noun slots stay
            # noun-only. Existing explicitly typed roles are left untouched.
            for index in range(2, len(atoms)):
                if (atoms[index].kind == 'noun'
                        and atoms[index - 1].kind == 'literal'
                        and atoms[index - 1].value == 'as'
                        and atoms[index - 2].kind in {'noun', 'relative_noun'}):
                    atoms[index] = Atom('predicate_complement')
            if not any(atom.kind == "literal" for atom in atoms):
                raise ValueError("no fixed-word anchor")
            variants.append(tuple(atoms))
        return CompiledPhrase(tuple(dict.fromkeys(variants)))
    except ValueError as error:
        return CompiledPhrase((), str(error))


@lru_cache(maxsize=4096)
def expression_key(phrase, nlp):
    """Only equal complete rule structures share an identity; never guess synonyms.

    Uncompiled labels keep separate identities. NP slot names A/B/～ compile to
    the same kind, while different constraints and alternative sets stay apart.
    """
    compiled = compile_phrase(phrase, nlp)
    if not compiled.variants:
        return ('unsupported', phrase)
    return ('compiled', tuple(sorted(
        tuple((atom.kind, atom.value, atom.surface, atom.degree, atom.verb_form) for atom in variant)
        for variant in compiled.variants
    )), tuple(sorted(FIXED_FORM_POLICIES.get(phrase, {}).items())),
        tuple(CANDIDATE_POLICIES.get(phrase, ())))


def _has_finite_verb(token):
    return has_finite_predicate(token)


def _modifier_ends(doc, start, sentence_end, noun_lemma):
    """An optional adjacent adjective/adverb chain modifying the fixed noun."""
    ends = [start]
    for end in range(start, sentence_end):
        noun = doc[end]
        if noun.pos_ == 'NOUN' and noun.lemma_.lower() == noun_lemma:
            modifiers = list(doc[start:end])
            allowed = {noun.i} | {t.i for t in modifiers}
            if all((t.pos_ in {'ADJ', 'ADV'} or t.tag_ in {'VBG', 'VBN'} and t.dep_ == 'amod') and t.dep_ in {'amod', 'advmod'}
                   and t.head.i in allowed for t in modifiers):
                ends.append(end)
            break
        if (noun.pos_ not in {'ADJ', 'ADV'} and not (noun.tag_ in {'VBG', 'VBN'} and noun.dep_ == 'amod')) or noun.is_punct:
            break
    return sorted(set(ends))


def _fixed_count_noun_ends(doc, start, sentence_end, lemma):
    determiner = doc[start].lower_ in {'a', 'an'}
    noun_start = start + 1 if determiner else start
    if noun_start >= sentence_end:
        return []
    ends = []
    for index in _modifier_ends(doc, noun_start, sentence_end, lemma):
        noun = doc[index]
        if noun.pos_ != 'NOUN' or noun.lemma_.lower() != lemma:
            continue
        if determiner:
            if noun.tag_ != 'NN' or doc[start].dep_ != 'det' or doc[start].head != noun:
                continue
        elif noun.tag_ != 'NNS':
            continue
        ends.append(index + 1)
    return ends


def _relative_noun_ends(doc, start, noun_ends, sentence_end):
    """Keep noun chunks; also allow one finite, comma-enclosed relative clause."""
    ends = list(noun_ends.get(start, []))
    for end in list(ends):
        if end >= sentence_end or doc[end].text != ',':
            continue
        noun = doc[end - 1]
        for relative in noun.children:
            if relative.dep_ != 'relcl' or not _has_finite_verb(relative):
                continue
            words = [t for t in relative.subtree if not t.is_punct]
            indexes = sorted(t.i for t in words)
            if not indexes or indexes[0] != end + 1:
                continue
            close = indexes[-1] + 1
            if (close >= sentence_end or doc[close].text != ','
                    or indexes != list(range(end + 1, close))):
                continue
            if (doc[end + 1].lower_ in {'who', 'whom', 'whose', 'which', 'that'}
                    and any(t.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for t in words)):
                ends.append(close + 1)
    return sorted(set(ends))


def _predicate_ends(doc, start, sentence_end, fixed):
    """A finite predicate may have its subject/auxiliary before 'no longer'."""
    ends = []
    for head in doc[start:sentence_end]:
        if not _has_finite_verb(head):
            continue
        subjects = [t for t in head.children if t.dep_ in {'nsubj', 'nsubjpass', 'csubj'}]
        if not subjects:
            continue
        allowed_before = set(fixed)
        for child in subjects + [t for t in head.children if t.dep_ in {'aux', 'auxpass'}]:
            allowed_before.update(t.i for t in child.subtree)
        members = list(head.subtree)
        if any(t.i < start and t.i not in allowed_before and t.dep_ != 'mark' for t in members):
            continue
        indexes = sorted(t.i for t in members if t.i >= start and not t.is_punct)
        if (indexes and indexes[0] == start and indexes[-1] < sentence_end
                and indexes == list(range(start, indexes[-1] + 1))):
            ends.append(indexes[-1] + 1)
    return sorted(set(ends))


def _temporal_repair_ends(doc, start, sentence_end, fixed):
    """Narrow recovery of the reviewed 'bell rings' parser ambiguity."""
    ends = []
    for head in doc[start:sentence_end]:
        if (head.lower_ not in TEMPORAL_FINITE_REPAIRS or head.pos_ != 'NOUN'
                or head.tag_ != 'NNS' or head.dep_ not in {'advcl', 'ccomp'}):
            continue
        members = list(head.subtree)
        if any(t.i < start and t.i not in fixed for t in members):
            continue
        indexes = sorted(t.i for t in members if t.i >= start and not t.is_punct)
        subject = list(doc[start:head.i])
        if (indexes == list(range(start, head.i + 1)) and subject
                and any(t.pos_ in {'NOUN', 'PROPN', 'PRON'} for t in subject)
                and all(t.pos_ in {'DET', 'ADJ', 'NOUN', 'PROPN', 'PRON'} for t in subject)):
            ends.append(head.i + 1)
    return ends


def _slot_ends(atom, doc, start, noun_ends, sentence_end, fixed=()):
    if start >= sentence_end:
        return []
    token = doc[start]
    if atom.kind == 'noun_prefix':
        return noun_prefix_ends(doc, start, sentence_end, atom.value)
    if atom.kind == 'coordinand':
        return coordinand_ends(doc, start, sentence_end, noun_ends, fixed)
    if atom.kind in {'mass_noun', 'plural_noun', 'person_noun', 'place_noun'}:
        return typed_noun_ends(atom.kind, doc, start, noun_ends)
    if atom.kind == 'comma':
        return [start + 1] if token.text == ',' else []
    if atom.kind == 'separator':
        return [start + 1] if token.text in {',', ';'} else []
    if atom.kind == 'subject_pronoun':
        return [start + 1] if token.pos_ == 'PRON' and token.dep_ in {'nsubj', 'nsubjpass'} else []
    if atom.kind == 'degree_phrase':
        ends = []
        for end in range(start + 1, sentence_end + 1):
            span = doc[start:end]
            if any(t.pos_ not in {'ADJ', 'ADV'} or t.is_punct for t in span):
                break
            head = span.root
            if head.pos_ in {'ADJ', 'ADV'} and all(
                    t == head or start <= t.head.i < end for t in span):
                ends.append(end)
        return ends
    if atom.kind == 'comparative':
        return comparative_ends(doc, start, sentence_end)
    if atom.kind == 'predicate_complement':
        # Temporal/manner 'as' introduces a clause, not an A-as-B complement.
        # Do not accept that clause's subject or its first adjective as B.
        if start > 0 and doc[start - 1].lower_ == 'as' and doc[start - 1].dep_ == 'mark':
            return []
        return sorted(set(noun_ends.get(start, []) + adjective_ends(doc, start, sentence_end)))
    if atom.kind in {'segment_clause', 'clause_prefix'}:
        return segment_clause_ends(doc, start, sentence_end, prefix=atom.kind == 'clause_prefix')
    if atom.kind == 'wh_clause':
        if token.lower_ not in {'what', 'which', 'who', 'whom', 'whose', 'when', 'where', 'why', 'how', 'whether'}:
            return []
        return _slot_ends(Atom('attached_clause'), doc, start, noun_ends, sentence_end, fixed)
    if atom.kind == 'quantity':
        return quantity_ends(doc, start, sentence_end)
    if atom.kind == 'noun_modifiers':
        return _modifier_ends(doc, start, sentence_end, atom.value)
    if atom.kind == 'relative_noun':
        return _relative_noun_ends(doc, start, noun_ends, sentence_end)
    if atom.kind == 'predicate':
        return _predicate_ends(doc, start, sentence_end, fixed)
    if atom.kind == "reflexive":
        return [start + 1] if token.lower_ in REFLEXIVES else []
    if atom.kind == "possessive":
        ends = []
        if token.lower_ in POSSESSIVES and token.dep_ == "poss":
            ends.append(start + 1)
        # the teacher's / Mary's / the younger brother's; require a noun head
        # after the case marker to avoid interpreting contraction 's as ownership.
        for index in range(start, min(start + 12, sentence_end)):
            part = doc[index]
            if part.is_punct:
                break
            if part.text in {"'s", "’s", "'", "’"} and part.dep_ == "case":
                owner = part.head
                head = owner.head
                left = min(t.i for t in owner.subtree)
                if owner.dep_ == "poss" and head.pos_ in {"NOUN", "PROPN"} and left == start:
                    ends.append(index + 1)
        return ends
    if atom.kind == 'fixed_count_noun':
        return _fixed_count_noun_ends(doc, start, sentence_end, atom.value)
    if atom.kind == "noun":
        return sorted(set(noun_ends.get(start, []) + prepositional_gerund_ends(doc, start, sentence_end)))
    if atom.kind == 'complement':
        return sorted(set(noun_ends.get(start, []) + _slot_ends(Atom('gerund'), doc, start, noun_ends, sentence_end)))
    if atom.kind == 'gerund':
        return gerund_ends(doc, start, sentence_end)
    if atom.kind == "infinitive":
        expected = "VB"
        if token.pos_ != "VERB" or token.tag_ != expected:
            return []
        members = [t for t in token.subtree if not t.is_punct]
        # A validated infinitival gap may include not/never attached to this
        # verb before the to marker. They are not fixed covered words.
        if any(t.i < start and t.dep_ != 'aux' and t.i not in fixed
               and not (fixed and min(fixed) < t.i < start
                        and t.pos_ in {'ADV', 'PART'} and t.dep_ in {'advmod', 'neg'}
                        and t.head == token) for t in members):
            return []
        subtree = sorted(t.i for t in members if t.i >= start)
        if subtree and subtree[0] == start and subtree == list(range(start, subtree[-1] + 1)):
            end = subtree[-1] + 1
            if end <= sentence_end:
                return [end]
    if atom.kind in {'clause', 'attached_clause', 'temporal_clause'}:
        ends = (_temporal_repair_ends(doc, start, sentence_end, fixed)
                if atom.kind == 'temporal_clause' else [])
        allowed_before = set(fixed) if atom.kind != 'clause' else set()
        for head in doc[start:sentence_end]:
            if not _has_finite_verb(head):
                continue
            members = list(head.subtree)
            if any(t.i < start and t.dep_ != 'mark' and t.i not in allowed_before for t in members):
                continue
            words = [t for t in members if t.i >= start and not t.is_punct]
            indexes = sorted(t.i for t in words)
            if (indexes and indexes[0] >= start and indexes[-1] < sentence_end
                    # A temporal slot ends before the following main clause;
                    # retain its conservative boundary/repair path rather than
                    # letting a main-clause root absorb an earlier time clause.
                    and (indexes == list(range(start, indexes[-1] + 1))
                         if atom.kind == 'temporal_clause'
                         else clause_content_end(doc, words, start, sentence_end) is not None)
                    and any(t.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for t in words)):
                ends.append(indexes[-1] + 1)
        return sorted(set(ends))
    return []


def _reaches_head(token, head, allowed_indexes):
    visited = set()
    while token.i != head.i:
        if token.i in visited or token.i not in allowed_indexes or token.head.i == token.i:
            return False
        visited.add(token.i)
        token = token.head
    return True


def _predicate_modifier_gap_ok(doc, start, end, previous_index):
    """Adverbs/negation inside one auxiliary or infinitival predicate only."""
    if previous_index is None:
        return False
    previous, target = doc[previous_index], doc[end]
    allowed = set(range(start, end + 1)) | {previous_index}
    heads = []
    # spaCy can put a copular adjective under be, or an auxiliary under the
    # lexical predicate. Accept either representation, never an unrelated verb.
    # A parallel predicate may put an auxiliary between its conjunction
    # and a focus adverb: but has also given ... .
    if previous.pos_ == 'CCONJ' and previous.dep_ == 'cc' and target.pos_ == 'ADV':
        predicate = target.head
        while predicate.pos_ == 'AUX' and predicate.dep_ in {'aux', 'auxpass', 'cop'} and predicate.head != predicate:
            predicate = predicate.head
        if (predicate.dep_ == 'conj' and predicate.head == previous.head
                and all(t.pos_ == 'AUX' and t.dep_ in {'aux', 'auxpass', 'cop'}
                        and t.head == predicate for t in doc[start:end])):
            return True
    if previous.pos_ == 'AUX':
        if target.head == previous and target.dep_ in {'acomp', 'attr', 'xcomp', 'oprd'}:
            heads = [previous, target]
        elif previous.head == target and previous.dep_ in {'aux', 'auxpass', 'cop'}:
            heads = [target]
    # In tend not to climb, not and to both belong to climb; climb is the
    # xcomp of tend. No vocabulary-specific permission is needed.
    if target.tag_ == 'TO' and target.dep_ == 'aux':
        predicate = target.head
        if (predicate.tag_ == 'VB' and predicate.pos_ in {'VERB', 'AUX'}
                and predicate.dep_ == 'xcomp' and predicate.head == previous):
            heads = [predicate]
            allowed.add(predicate.i)
    return bool(heads) and all(
        token.pos_ in {'ADV', 'PART'} and token.dep_ in {'advmod', 'neg'}
        and any(_reaches_head(token, head, allowed) for head in heads)
        for token in doc[start:end]
    )


# Common particles/directional components, not expression-specific exceptions.
# Parser tags such as ADV/advmod do not prove that a word is dispensable.
PROTECTED_VERB_PARTICLES = {
    'about', 'across', 'ahead', 'along', 'around', 'away', 'back', 'down',
    'forth', 'forward', 'in', 'into', 'off', 'on', 'out', 'over',
    'round', 'through', 'up',
}


def _modifier_gap_ok(doc, start, end, previous_index=None):
    """A bounded gap must modify its anchor without erasing verb particles."""
    for token in doc[start:end]:
        if token.dep_ == 'prt' or (
                token.lower_ in PROTECTED_VERB_PARTICLES
                and token.dep_ == 'advmod' and token.head.pos_ in {'VERB', 'AUX'}):
            return False
    if _predicate_modifier_gap_ok(doc, start, end, previous_index):
        return True
    target = doc[end]
    # An intervening adverb can modify the preceding fixed predicate, while
    # the following fixed preposition still attaches to that same predicate.
    if (previous_index is not None and target.pos_ == 'ADP'
            and target.head.i == previous_index
            and doc[previous_index].pos_ in {'VERB', 'AUX', 'ADJ', 'ADV'}):
        allowed = set(range(start, end + 1)) | {previous_index}
        if all(token.pos_ == 'ADV' and token.dep_ == 'advmod'
               and _reaches_head(token, doc[previous_index], allowed)
               for token in doc[start:end]):
            return True
    participle = target.pos_ == 'VERB' and target.tag_ in {'VBG', 'VBN'}
    if target.pos_ not in {'NOUN', 'PROPN', 'ADJ', 'ADV'} and not participle:
        return False
    allowed = set(range(start, end + 1))
    for token in doc[start:end]:
        if token.is_punct or token.dep_ not in {
            'amod', 'advmod', 'det', 'predet', 'compound', 'nummod',
            'quantmod', 'cc', 'conj', 'preconj', 'npadvmod',
        } or not _reaches_head(token, target, allowed):
            return False
    return True


def _separated_object_ok(doc, start, particle_index, verb_index):
    """Use contextual particle/object relations, without per-phrase allowlists."""
    verb, particle = doc[verb_index], doc[particle_index]
    if verb.pos_ != 'VERB' or particle.dep_ != 'prt' or particle.head.i != verb.i:
        return False
    members = list(doc[start:particle_index])
    heads = [token for token in members
             if token.dep_ in {'dobj', 'obj'} and token.head.i == verb.i]
    allowed = set(range(start, particle_index))
    return any(all(_reaches_head(token, head, allowed) for token in members)
               for head in heads)


def find_phrase_matches(doc, phrase_set, nlp):
    """Return actual spans, original textbook labels and fixed-word positions."""
    if len(phrase_set) > 32:
        _prime_literal_atoms(phrase_set, nlp)
    noun_ends = noun_candidates(doc)
    gap_limit = int(os.environ.get("PHRASE_GAP_LIMIT", "8"))
    if gap_limit not in {0, 4, 8}:
        raise ValueError("PHRASE_GAP_LIMIT must be 0, 4 or 8")
    # Contractions/punctuation are kept in doc; never match across sentences.
    candidates = []
    support = {}
    representatives = {}
    for phrase in sorted(phrase_set):
        compiled = compile_phrase(phrase, nlp)
        support[phrase] = {
            "status": "rule_available" if compiled.variants else "unsupported",
            "reason": compiled.reason,
        }
        identity = expression_key(phrase, nlp)
        if identity in representatives:
            continue
        representatives[identity] = phrase
        policy = FIXED_FORM_POLICIES.get(phrase, {})
        exact_surface = policy.get('exact_surface', False)
        allow_gaps = policy.get('allow_gaps', True)
        search_patterns = [(atoms, False) for atoms in compiled.variants]
        if gap_limit:
            for atoms in compiled.variants:
                if (len(atoms) == 3 and atoms[0].kind == 'literal'
                        and atoms[1].kind == 'literal' and atoms[2].kind == 'noun'):
                    search_patterns.append(((atoms[0], atoms[2], atoms[1]), True))
        for atoms, separated in search_patterns:
            for sentence in doc.sents:
                def walk(position, offset, fixed, skipped=()):
                    if offset == len(atoms):
                        return [(position, fixed, skipped)]
                    if position >= sentence.end:
                        return []
                    atom = atoms[offset]
                    token = doc[position]
                    if atom.kind == "literal":
                        if _literal_matches(atom, token, nlp, exact_surface):
                            return walk(position + 1, offset + 1, fixed + (position,), skipped)
                        found = []
                        if gap_limit and allow_gaps and fixed and not separated:
                            for candidate in range(position + 1, min(position + gap_limit + 1, sentence.end)):
                                candidate_token = doc[candidate]
                                if _literal_matches(atom, candidate_token, nlp, exact_surface):
                                    if _modifier_gap_ok(doc, position, candidate, fixed[-1]):
                                        found.extend(walk(candidate + 1, offset + 1, fixed + (candidate,),
                                                          skipped + tuple(range(position, candidate))))
                        return found
                    found = []
                    ends = _slot_ends(atom, doc, position, noun_ends, sentence.end, fixed)
                    if separated and offset == 1:
                        ends = [end for end in range(position + 1, min(position + gap_limit + 1, sentence.end))
                                if _separated_object_ok(doc, position, end, fixed[0])]
                    for end in ends:
                        next_fixed = fixed + (position,) if atom.kind == 'reflexive' else fixed
                        if atom.kind == 'fixed_count_noun':
                            next_fixed = fixed + tuple(i for i in range(position, end)
                                if token_lemma(doc[i], nlp) == atom.value
                                or doc[i].lower_ in {'a', 'an'} and doc[i].dep_ == 'det')
                        found.extend(walk(end, offset + 1, next_fixed, skipped))
                    return found

                for start in range(sentence.start, sentence.end):
                    for end, fixed, skipped in walk(start, 0, ()):
                        # Validate before overlap selection; rejected candidates must
                        # not occupy tokens and suppress another valid expression.
                        if candidate_allowed(phrase, doc, fixed,
                                include_experimental=os.environ.get('PHRASE_CANDIDATE_CHECKS', '0') == '1'):
                            candidates.append((start, end, phrase, fixed, skipped))
    # A candidate must not bypass another registered expression's fixed
    # anchor from the same start when that rival needs no extra skipped words.
    # Keep genuine object slots separate: only modifier-gap traversal is tracked.
    by_start = {}
    for start, end, phrase, fixed, skipped in candidates:
        if fixed:
            by_start.setdefault(start, []).append(
                (phrase, fixed[0], frozenset(fixed), frozenset(skipped)))
    filtered = []
    for candidate in candidates:
        start, end, phrase, fixed, skipped = candidate
        skipped_set = frozenset(skipped)
        conflicts = skipped and any(
            other_phrase != phrase and first == fixed[0]
            and other_skipped <= skipped_set and bool(other_fixed & skipped_set)
            for other_phrase, first, other_fixed, other_skipped in by_start.get(start, ())
        )
        if not conflicts:
            filtered.append(candidate)
    candidates = filtered
    # Keep the existing priority; only fixed anchors compete for occupancy.
    # Slot/object spans may contain another expression with different anchors.
    candidates.sort(key=lambda row: (-(row[1] - row[0]), -len(row[3]), row[2], row[0]))
    occupied_fixed = set()
    accepted = []
    for start, end, phrase, fixed, skipped in candidates:
        fixed_indexes = set(fixed)
        if fixed_indexes.isdisjoint(occupied_fixed):
            occupied_fixed.update(fixed_indexes)
            span = doc[start:end]
            accepted.append({
                "phrase": phrase, "text": span.text,
                "start_char": span.start_char, "end_char": span.end_char,
                "fixed_doc_indexes": list(fixed),
            })
    accepted.sort(key=lambda row: (row["start_char"], row["phrase"]))
    return accepted, support
