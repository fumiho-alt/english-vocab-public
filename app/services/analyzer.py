from analyze import analyze_text, nlp
from app.services.basic_words import filter_unknown_words
from phrase_patterns import expression_key
from app.database.connection import get_connection
from app.repositories.selected_books import (
    get_selected_vocab_books,
    get_selected_phrase_books,
)


def sources_for(expressions, books, key=None):
    if key is None:
        key = lambda value: value
    book_keys = {book["id"]: {key(value) for value in book["expressions"]} for book in books}
    return {
        expression: [
            {"id": book["id"], "name": book["name"]}
            for book in books if key(expression) in book_keys[book["id"]]
        ]
        for expression in expressions
    }


def analyze_sentence(text: str, vocab_book_ids: list[int], phrase_book_ids: list[int], exclude_basic_words: bool = False):
    vocab_books = get_selected_vocab_books(vocab_book_ids)
    phrase_books = get_selected_phrase_books(phrase_book_ids)
    word_set = set().union(*(book["expressions"] for book in vocab_books))
    phrase_set = set().union(*(book["expressions"] for book in phrase_books))
    doc = nlp(text)
    result = analyze_text(text, word_set, phrase_set, doc=doc)
    target_indexes = set(result["coverage_target_indexes"])

    # Every selected book is compared against the union's same target positions.
    def book_coverages(books, is_phrase):
        coverages = []
        for book in books:
            words = set() if is_phrase else book["expressions"]
            phrases = book["expressions"] if is_phrase else set()
            single = analyze_text(text, words, phrases, target_indexes, doc=doc)
            coverages.append({
                "id": book["id"], "name": book["name"],
                "covered_count": single["covered_count"],
                "coverage": single["coverage"],
            })
        return coverages

    result["expected_words"] = sorted(result["expected_word_frequency"])
    result["unknown_words"] = sorted(result["unknown_word_frequency"])
    result["word_sources"] = sources_for(
        result["expected_words"] + result["unknown_words"], vocab_books
    )
    result["phrase_sources"] = sources_for(
        result["found_phrases"], phrase_books,
        key=lambda phrase: expression_key(phrase, nlp),
    )
    # Old/demo databases may predate the optional textbook-number table.
    with get_connection() as conn:
        has_entries = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='phrase_book_entries'"
        ).fetchone()
        numbered = conn.execute(
            "SELECT e.phrase_book_id, p.phrase, e.entry_number "
            "FROM phrase_book_entries e JOIN phrases p ON p.id=e.phrase_id"
        ).fetchall() if has_entries else []
    numbers_by_key = {}
    for book_id, label, number in numbered:
        if book_id in phrase_book_ids:
            numbers_by_key.setdefault((book_id, expression_key(label, nlp)), set()).add(number)
    for label, sources in result["phrase_sources"].items():
        for source in sources:
            numbers = numbers_by_key.get((source["id"], expression_key(label, nlp)))
            if numbers:
                source["entry_numbers"] = sorted(numbers)
    result["vocab_book_coverages"] = book_coverages(vocab_books, False)
    result["phrase_book_coverages"] = book_coverages(phrase_books, True)
    return filter_unknown_words(result, exclude_basic_words)
