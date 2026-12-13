"""Candidate ends for shared slot types; walk still verifies following anchors.

A subtree is a candidate, not permission to consume the remainder of a sentence.
Keep base NP ends so a following fixed word can finish the same template.
"""

from nlp_helpers import has_finite_predicate

HARD_BOUNDARIES = {'.', ';', ':', '!', '?'}
FINITE_TAGS = {'VBD', 'VBP', 'VBZ', 'MD'}


def _contiguous_end(tokens, start, sentence_end):
    tokens = list(tokens)
    if not tokens or any(t.i < start or t.i >= sentence_end for t in tokens):
        return None
    indexes = sorted(t.i for t in tokens)
    if indexes[0] != start or indexes != list(range(start, indexes[-1] + 1)):
        return None
    while tokens and tokens[-1].is_punct:
        tokens.pop()
    if not tokens or any(t.text in HARD_BOUNDARIES for t in tokens):
        return None
    return tokens[-1].i + 1



# A quoted word or phrase can be used as a nominal expression regardless of
# the POS of its contents (for example, the word 'run' remains a verb lexically).
QUOTE_PAIRS = {"'": "'", '"': '"', "‘": "’", "“": "”"}


def _quoted_label_end(doc, start, sentence_end):
    closing = QUOTE_PAIRS.get(doc[start].text)
    if closing is None:
        return None
    has_word = False
    for index in range(start + 1, sentence_end):
        token = doc[index]
        if token.text == closing:
            return index + 1 if has_word else None
        if token.text in HARD_BOUNDARIES or token.is_quote:
            return None
        has_word = has_word or token.is_alpha
    return None


def _quoted_nominal_ends(doc, start, sentence_end):
    end = _quoted_label_end(doc, start, sentence_end)
    if end is None:
        return []
    ends = [end]
    while end < sentence_end:
        cursor = end
        if doc[cursor].text == ',':
            cursor += 1
            if cursor < sentence_end and doc[cursor].lower_ in {'and', 'or'}:
                cursor += 1
        elif doc[cursor].lower_ in {'and', 'or'}:
            cursor += 1
        else:
            break
        if cursor >= sentence_end:
            break
        next_end = _quoted_label_end(doc, cursor, sentence_end)
        if next_end is None:
            break
        ends.append(next_end)
        end = next_end
    return ends


# Closed grammatical class, not an idiom allowlist. Numerals are handled by
# their tag. These heads can stand nominally before an of-complement.
PARTITIVE_HEADS = {
    'all', 'any', 'both', 'each', 'either', 'enough', 'few', 'fewer',
    'half', 'little', 'less', 'many', 'more', 'most', 'much',
    'neither', 'none', 'one', 'several', 'some',
}


def _add_partitive_candidates(doc, ends):
    """Reuse nominal complements to build most/some/three of ... candidates."""
    # Work right-to-left so a nested partitive can reuse its completed object.
    for head in reversed(doc):
        if not (head.lower_ in PARTITIVE_HEADS or head.tag_ == 'CD'):
            continue
        if head.pos_ not in {'ADJ', 'DET', 'PRON', 'NUM', 'NOUN'}:
            continue
        for prep in head.children:
            if prep.lower_ != 'of' or prep.dep_ != 'prep' or prep.i != head.i + 1:
                continue
            objects = [child for child in prep.children if child.dep_ in {'pobj', 'obj'}]
            if not objects:
                continue
            object_start = prep.i + 1
            object_ends = [end for end in ends.get(object_start, ())
                           if end <= head.sent.end and any(object_start <= obj.i < end for obj in objects)]
            if not object_ends:
                continue
            prefix_indexes = {head.i}
            for child in head.children:
                if child.i < head.i and child.dep_ in {'det', 'predet', 'advmod', 'quantmod', 'nummod'}:
                    members = list(child.subtree)
                    if all(token.i < head.i for token in members):
                        prefix_indexes.update(token.i for token in members)
            for start in range(min(prefix_indexes), head.i + 1):
                if any(index not in prefix_indexes for index in range(start, head.i + 1)):
                    continue
                for end in object_ends:
                    if _contiguous_end(list(doc[start:end]), start, head.sent.end) == end:
                        ends.setdefault(start, set()).add(end)


def noun_candidates(doc):
    """Base noun phrases, their complete modifiers, and finite wh complements."""
    ends = {}
    for chunk in doc.noun_chunks:
        sentence_end = chunk.root.sent.end
        # Preserve the existing short NP contract for adjuncts such as
        # "the noise from the road". Extend reviewed structural categories:
        # of-complements, relative/reduced-relative modifiers and coordination.
        selected = {t.i: t for t in chunk}
        postmodifier_ends = []
        for child in chunk.root.children:
            # A comma-introduced relative clause adds information outside the
            # core NP. The explicit relative_noun slot handles reviewed
            # interruptions separately (for example, give A a hand).
            if (child.dep_ == 'relcl' and any(
                    t.text == ',' for t in doc[chunk.end:child.left_edge.i])):
                continue
            postmodifier = (chunk.root.pos_ in {'NOUN', 'PROPN'}
                            and child.dep_ in {'amod', 'appos'}
                            and child.pos_ == 'ADJ' and child.i >= chunk.end)
            if (child.dep_ in {'conj', 'cc', 'acl', 'relcl'}
                    or child.dep_ == 'prep' and child.lower_ == 'of'
                    or postmodifier):
                selected.update((t.i, t) for t in child.subtree)
            if postmodifier:
                # Keep the endpoint before its own PP as well. The next fixed
                # anchor may be that preposition (amount payable / to ...).
                postmodifier_ends.append(child.i + 1)
        # Punctuation between selected constituents belongs to that phrase.
        if selected:
            for token in doc[min(selected):max(selected) + 1]:
                if token.is_punct:
                    selected[token.i] = token
        members = sorted(selected.values(), key=lambda t: t.i)
        for start in range(chunk.start, chunk.root.i + 1):
            candidates = ends.setdefault(start, set())
            candidates.add(chunk.end)
            # Determiners may already be consumed by a fixed template anchor.
            candidate = _contiguous_end([t for t in members if t.i >= start], start, sentence_end)
            if candidate is not None:
                candidates.add(candidate)
            for post_end in postmodifier_ends:
                prefix = [t for t in members if start <= t.i < post_end]
                prefix_end = _contiguous_end(prefix, start, sentence_end)
                if prefix_end is not None:
                    candidates.add(prefix_end)
    _add_partitive_candidates(doc, ends)
    for token in doc:
        if token.tag_ not in {'WP', 'WDT'}:
            continue
        for head in token.ancestors:
            finite = has_finite_predicate(head)
            # A mistagged NNS can still have an explicit subject and object
            # inside a wh complement. Require those independent relations.
            structural_predicate = (
                head.pos_ == 'NOUN' and head.tag_ == 'NNS'
                and head.dep_ == 'pcomp' and token.dep_ == 'dobj'
                and token.head == head
            )
            if not (finite or structural_predicate) or not any(c.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for c in head.children):
                continue
            # The parent clause contains earlier text and is rejected here.
            candidate = _contiguous_end(sorted(head.subtree, key=lambda t: t.i), token.i, token.sent.end)
            if candidate is not None:
                ends.setdefault(token.i, set()).add(candidate)
    for token in doc:
        if token.text in QUOTE_PAIRS:
            quoted_ends = _quoted_nominal_ends(doc, token.i, token.sent.end)
            if quoted_ends:
                ends.setdefault(token.i, set()).update(quoted_ends)
    return {start: sorted(values) for start, values in ends.items()}


def clause_content_end(doc, tokens, start, sentence_end):
    """A clause may contain commas, but must not skip lexical tokens."""
    indexes = {token.i for token in tokens if not token.is_punct}
    if not indexes or min(indexes) < start or max(indexes) >= sentence_end:
        return None
    end = max(indexes) + 1
    if any(index not in indexes and not (doc[index].is_punct and doc[index].text == ',')
           for index in range(start, end)):
        return None
    return end


def gerund_ends(doc, start, sentence_end):
    """Keep model tags intact; accept verbal or auxiliary -ing phrase heads."""
    token = doc[start]
    if token.pos_ not in {'VERB', 'AUX'} or token.tag_ != 'VBG':
        return []
    members = list(token.subtree)
    if any(t.i < start and t.dep_ != 'aux' for t in members):
        return []
    # Do not absorb a comma-introduced, nonrestrictive relative clause attached
    # to an object (moving to social media, which ...).
    excluded = set()
    for child in members:
        if (child.dep_ == 'relcl' and child.head.i < child.left_edge.i
                and any(t.text == ',' for t in doc[child.head.i + 1:child.left_edge.i])):
            excluded.update(t.i for t in child.subtree)
    words = [t for t in members if t.i >= start and t.i not in excluded]
    words.sort(key=lambda t: t.i)
    end = _contiguous_end(words, start, sentence_end)
    return [end] if end is not None else []


def prepositional_gerund_ends(doc, start, sentence_end):
    """Use actual ADP attachment, not the spelling 'to', as the gate."""
    token = doc[start]
    if (start == 0 or token.dep_ != 'pcomp' or token.head != doc[start - 1]
            or token.head.pos_ != 'ADP'):
        return []
    return gerund_ends(doc, start, sentence_end)


def quantity_ends(doc, start, sentence_end):
    """A contiguous cardinal quantity, not an arbitrary adjective or noun."""
    ends = []
    for index in range(start, sentence_end):
        token = doc[index]
        if token.like_num and token.tag_ == 'CD':
            ends.append(index + 1)
        else:
            break
    return ends


def typed_noun_ends(kind, doc, start, noun_ends):
    ends = noun_ends.get(start, [])
    if kind in {'person_noun', 'place_noun'}:
        # Role is preserved in expression identity; no semantic classifier is
        # claimed for common nouns such as teacher or office.
        return ends
    results = []
    for end in ends:
        roots = [t for t in doc[start:end] if t.head.i < start or t.head.i >= end or t.head == t]
        if not roots:
            continue
        head = roots[0]
        if kind == 'plural_noun' and head.tag_ in {'NNS', 'NNPS'}:
            results.append(end)
        elif kind == 'mass_noun' and head.tag_ == 'NN':
            # Reject plural heads. Mass/count meaning remains outside this
            # lexical/syntactic candidate detector's guarantee.
            results.append(end)
    return results


def adjective_ends(doc, start, sentence_end):
    ends = []
    for index in range(start, sentence_end):
        token = doc[index]
        if token.pos_ == 'ADJ':
            ends.append(index + 1)
        elif token.pos_ != 'ADV':
            break
    return ends


def comparative_ends(doc, start, sentence_end):
    token = doc[start]
    if token.lower_ in {'more', 'less'} and start + 1 < sentence_end:
        return adjective_ends(doc, start + 1, sentence_end)
    return [start + 1] if token.tag_ in {'JJR', 'RBR'} else []


def segment_clause_ends(doc, start, sentence_end, prefix=False):
    """Finite subject/predicate segments; prefix mode awaits fixed complements.

    This is a syntax candidate, not an arbitrary text wildcard. Separators are
    explicit template atoms and must still be consumed by walk.
    """
    trimmed_end = sentence_end
    while trimmed_end > start and doc[trimmed_end - 1].is_punct:
        trimmed_end -= 1
    candidates = (range(start + 1, trimmed_end + 1) if prefix else
                  [i for i in range(start + 1, trimmed_end) if doc[i].text in {',', ';'}] + [trimmed_end])
    ends = []
    for end in candidates:
        if any(t.text in {'.', '!', '?', ':'} for t in doc[start:end]):
            continue
        if prefix and any(t.text in {',', ';'} for t in doc[start:end]):
            continue
        for head in doc[start:end]:
            subjects = [c for c in head.children if c.dep_ in {'nsubj', 'nsubjpass', 'csubj'} and start <= c.i < end]
            if has_finite_predicate(head) and subjects:
                ends.append(end)
                break
    return sorted(set(ends))


def noun_prefix_ends(doc, start, sentence_end, noun_lemma):
    """Return the boundary before a fixed noun, not the noun's own NP end."""
    for end in range(start + 1, sentence_end):
        noun = doc[end]
        if noun.is_punct:
            return []
        if noun.pos_ == 'NOUN' and noun.lemma_.lower() == noun_lemma:
            allowed = set(range(start, end + 1))
            for modifier in doc[start:end]:
                if (modifier.pos_ not in {'DET', 'ADJ', 'ADV', 'NUM', 'PRON'}
                        and modifier.tag_ not in {'VBG', 'VBN'}):
                    return []
                if modifier.dep_ not in {'det', 'predet', 'amod', 'advmod', 'nummod', 'quantmod', 'poss'}:
                    return []
                current, seen = modifier, set()
                while current != noun:
                    if current.i not in allowed or current.i in seen or current.head == current:
                        return []
                    seen.add(current.i); current = current.head
            return [end]
        if noun.pos_ not in {'DET', 'ADJ', 'ADV', 'NUM', 'PRON'} and noun.tag_ not in {'VBG', 'VBN'}:
            return []
    return []


def coordinand_ends(doc, start, sentence_end, noun_ends, fixed):
    """Nominal, adjectival or verbal coordinates sharing a parsed conjunction."""
    coordinators = [doc[i] for i in fixed if doc[i].pos_ == 'CCONJ' and doc[i].dep_ == 'cc']
    coordinator = coordinators[-1] if coordinators else None
    if coordinator is not None and not (min(fixed) <= coordinator.head.i < coordinator.i):
        return []
    results = set()
    # Basic nominal/adjectival candidates are retained. The next fixed
    # conjunction still has to match at their endpoint in walk.
    for end in noun_ends.get(start, []):
        head = doc[start:end].root
        if coordinator is None or head.dep_ == 'conj' and head.head == coordinator.head:
            results.add(end)
    for head in doc[start:sentence_end]:
        if head.pos_ not in {'VERB', 'AUX', 'ADJ', 'ADV'}:
            continue
        if coordinator is not None and not (head.dep_ == 'conj' and head.head == coordinator.head):
            continue
        prefix = list(doc[start:head.i])
        allowed = set(range(start, head.i + 1))
        prefix_ok = True
        for token in prefix:
            if not ((token.pos_ == 'AUX' and token.dep_ in {'aux', 'auxpass', 'cop'})
                    or token.pos_ in {'ADV', 'PART'} and token.dep_ in {'advmod', 'neg'}):
                prefix_ok = False; break
            current, seen = token, set()
            while current != head:
                if current.i not in allowed or current.i in seen or current.head == current:
                    prefix_ok = False; break
                seen.add(current.i); current = current.head
            if not prefix_ok:
                break
        if not prefix_ok:
            continue
        excluded = set()
        for child in head.children:
            if child.dep_ in {'cc', 'conj', 'punct'}:
                excluded.update(token.i for token in child.subtree)
        members = [token for token in head.subtree if start <= token.i < sentence_end and token.i not in excluded]
        end = _contiguous_end(sorted(members, key=lambda t: t.i), start, sentence_end)
        if end is not None:
            results.add(end)
    return sorted(results)
