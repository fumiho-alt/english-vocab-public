import os
import spacy
from collections import Counter
from phrase_patterns import find_phrase_matches
from nlp_helpers import token_lemma



NLP_MODEL = os.environ.get("ENGLISH_NLP_MODEL", "en_core_web_trf")
nlp = spacy.load(NLP_MODEL)
def analyze_text(text,word_set,phrase_set,coverage_target_indexes=None,doc=None):

    if doc is None:
        doc = nlp(text)
    elif doc.text != text:
        raise ValueError("The parsed document must match the input text")

    surface_tokens=[]
    lemma_tokens=[]
    proper_noun_indexes=set()
    proper_entity_types={
        "PERSON",
        "ORG",
        "GPE",
        "LOC",
        "NORP",
        "FAC",
        "PRODUCT",
        "EVENT",
        "WORK_OF_ART",
        "LAW",
        "LANGUAGE",
        }
    for token in doc:
        if token.is_alpha:
            current_index=len(lemma_tokens)
            surface_tokens.append(token.text.lower())
            lemma_tokens.append(token_lemma(token, nlp))
            if token.ent_type_ in proper_entity_types:
                proper_noun_indexes.add(current_index)
    matches, phrase_support = find_phrase_matches(doc, phrase_set, nlp)
    found_phrases = {match["phrase"] for match in matches}
    phrase_frequency = Counter(match["phrase"] for match in matches)
    # Only fixed textbook words are covered. Object placeholders do not turn
    # unseen nouns into covered vocabulary merely by occupying A/B/～.
    doc_to_alpha = {token.i: index for index, token in enumerate(
        token for token in doc if token.is_alpha
    )}
    used_indexes = {
        doc_to_alpha[index]
        for match in matches for index in match["fixed_doc_indexes"]
        if index in doc_to_alpha
    }
    phrase_matches = [
        {key: value for key, value in match.items() if key != "fixed_doc_indexes"}
        for match in matches
    ]

    ignore_set = {
        #冠詞
        "a","an","the",
        #代名詞
        "i","you","he","she","it","we","they","me","him","her","us","them","my","your","his","its","our","their",
        #be動詞
        "be",
        #助動詞
        "can","will","may","must","shall",
        #接続詞
        "and","or","but",
        #前置詞
        "of","to","in","on","at","for","from","with","by",
        #指示語
        "this","that","these","those",

        
    }
    ignored_words=[]
    expected_words=[]
    unknown_words=[]
    proper_nouns=[]
    for i,lemma in enumerate(lemma_tokens):
        if i in used_indexes:
            continue
        if i in proper_noun_indexes and lemma not in word_set:
            proper_nouns.append(surface_tokens[i])
        elif lemma in ignore_set:
            ignored_words.append(lemma)
        elif lemma in word_set:
            expected_words.append(lemma)
        else:
            unknown_words.append(lemma)
    expected_word_frequency=Counter(expected_words)
    unknown_word_frequency=Counter(unknown_words)
    # Exclusions apply even inside detected phrases. Freeze this denominator
    # before scoring individual books, including the existing proper-name rule.
    if coverage_target_indexes is None:
        coverage_target_indexes = {
            i for i, lemma in enumerate(lemma_tokens)
            if lemma not in ignore_set
            and not (i in proper_noun_indexes and lemma not in word_set)
        }
    covered_indexes = used_indexes | {
        i for i, lemma in enumerate(lemma_tokens) if lemma in word_set
    }
    covered_count = len(covered_indexes & coverage_target_indexes)
    total_count = len(coverage_target_indexes)


    if total_count == 0:
        coverage = 0
    else:
        coverage = covered_count / total_count * 100
    return {
        "found_phrases": sorted(found_phrases),
        "phrase_matches": phrase_matches,
        "phrase_support": phrase_support,
        "surface_tokens":surface_tokens,
        "lemma_tokens":lemma_tokens,
         "used_indexes": sorted(used_indexes),
        "ignored_words": ignored_words,
        "expected_words": expected_words,
        "unknown_words": unknown_words,
        "expected_word_frequency": dict(expected_word_frequency),
        "unknown_word_frequency": dict(unknown_word_frequency),
        "phrase_frequency": dict(phrase_frequency),
        "coverage": round(coverage, 1),
        "covered_count": covered_count,
        "target_count": total_count,
        "coverage_target_indexes": sorted(coverage_target_indexes),
        "proper_nouns":proper_nouns,
    
    }
