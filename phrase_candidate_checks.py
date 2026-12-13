"""Second-stage candidate checks; rules are opted into by textbook label.

Experimental: parser complement relations can also describe valid depictive
uses (made it safe and sound). This is not a semantic correctness guarantee.
"""
from phrase_metadata import CANDIDATE_POLICIES

CANDIDATE_CONSTRAINTS = {'make it': ('exclude_object_complement',)}


def _has_object_complement(doc, fixed):
    if len(fixed) < 2:
        return False
    predicate, obj = doc[fixed[0]], doc[fixed[1]]
    complement_pos = {'ADJ', 'NOUN', 'PROPN', 'VERB'}
    # The English models commonly attach 'it' as the subject of a complement.
    if (obj.dep_ in {'nsubj', 'nsubjpass'} and obj.head.head.i == predicate.i
            and obj.head.dep_ in {'ccomp', 'xcomp'}
            and obj.head.pos_ in complement_pos):
        return True
    # Also handle the direct-object + object-predicate representation.
    return (obj.dep_ in {'dobj', 'obj'} and obj.head.i == predicate.i
            and any(child.dep_ in {'oprd', 'acomp', 'xcomp'}
                    and child.pos_ in complement_pos
                    for child in predicate.children))


def candidate_allowed(phrase, doc, fixed, include_experimental=True):
    constraints = CANDIDATE_POLICIES.get(phrase, ())
    if include_experimental:
        constraints += CANDIDATE_CONSTRAINTS.get(phrase, ())
    for constraint in constraints:
        if constraint == 'exclude_object_complement':
            if _has_object_complement(doc, fixed):
                return False
        elif constraint == 'exclude_nominal_or_predicative_adverb':
            tail = doc[fixed[-1]]
            if (tail.head.pos_ in {'NOUN', 'PROPN'}
                    or tail.dep_ in {'amod', 'det', 'attr', 'acomp', 'oprd', 'dobj', 'pobj', 'nsubj'}):
                return False
        elif constraint == 'exclude_explicit_spatial_degree':
            tail = doc[fixed[-1]]
            if tail.i + 1 < tail.sent.end:
                following = doc[tail.i + 1]
                if (following.lower_ in {'up', 'down', 'away', 'ahead', 'behind', 'back', 'out', 'off', 'from'}
                        and (following.head == tail or tail.head == following or following.head == tail.head)):
                    return False
        else:
            raise ValueError('unknown candidate constraint: ' + constraint)
    return True
