"""Conservative repairs using existing model dictionaries and clause structure."""
FINITE_TAGS = {'VBD', 'VBP', 'VBZ', 'MD'}


def token_lemma(token, nlp):
    lemma = token.lemma_.lower()
    # Some parses tag a lexical past verb as AUX and leave its lemma unchanged.
    # Use the model's irregular-verb dictionary, not an app-specific word list.
    if token.pos_ == 'AUX' and token.tag_ in {'VBD', 'VBN'} and lemma == token.lower_:
        exceptions = nlp.get_pipe('lemmatizer').lookups.get_table('lemma_exc', {})
        alternatives = exceptions.get('verb', {}).get(token.lower_, [])
        if len(alternatives) == 1:
            return alternatives[0]
    return lemma


def has_finite_predicate(token):
    if token.pos_ not in {'VERB', 'AUX'}:
        return False
    children = list(token.children)
    if token.tag_ in FINITE_TAGS or any(
        child.dep_ in {'aux', 'auxpass'} and child.tag_ in FINITE_TAGS
        for child in children
    ):
        return True
    # A plain present verb may be tagged VB instead of VBP. Require its own
    # subject and a finite-clause relation, and reject explicit infinitives.
    return (
        token.tag_ == 'VB' and token.dep_ in {'ROOT', 'ccomp', 'advcl', 'pcomp'}
        and any(c.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for c in children)
        and not any(c.tag_ == 'TO' for c in children)
    )
