"""Register a vocabulary/phrase book from UTF-8 CSV; audit unless --apply.

Required columns: word,meaning (vocab) or phrase,meaning (phrase).
Imports are atomic, repeated entries/links are idempotent, existing meanings
are preserved and conflicts reported. The database must already exist.
"""
import argparse
import csv
import json
from pathlib import Path
import sqlite3

TABLES = {
    "vocab": ("vocab_books", "words", "word", "vocab_book_words", "vocab_book_id", "word_id"),
    "phrase": ("phrase_books", "phrases", "phrase", "phrase_book_phrases", "phrase_book_id", "phrase_id"),
}


def read_book_csv(source, kind):
    if kind not in TABLES:
        raise ValueError("kind must be vocab or phrase")
    column = TABLES[kind][2]
    seen = {}
    duplicates = 0
    with Path(source).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != [column, "meaning"]:
            raise ValueError(f"Required CSV header: {column},meaning")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Wrong column count at line {reader.line_num}")
            expression, meaning = row[column].strip(), row["meaning"].strip()
            if kind == "vocab":
                expression = expression.lower()
            if not expression or not meaning:
                raise ValueError(f"Blank expression or meaning at line {reader.line_num}")
            if expression in seen:
                if seen[expression] != meaning:
                    raise ValueError(f"Conflicting duplicate at line {reader.line_num}")
                duplicates += 1
            else:
                seen[expression] = meaning
    if not seen:
        raise ValueError("CSV contains no entries")
    return list(seen.items()), duplicates


def import_book_csv(source, kind, book_name, db_path, apply=False):
    if not isinstance(book_name, str) or not book_name.strip():
        raise ValueError("Book name must not be blank")
    entries, duplicates = read_book_csv(source, kind)
    report = dict(kind=kind, book_name=book_name.strip(), unique_entries=len(entries),
                  duplicates_in_file=duplicates, applied=apply)
    if not apply:
        return report
    book_table, table, column, links, book_column, item_column = TABLES[kind]
    conn = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=rw", uri=True)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.execute(f"INSERT OR IGNORE INTO {book_table}(name) VALUES (?)", (book_name.strip(),))
            book_id = conn.execute(f"SELECT id FROM {book_table} WHERE name=?", (book_name.strip(),)).fetchone()[0]
            before = conn.execute(f"SELECT COUNT(*) FROM {links} WHERE {book_column}=?", (book_id,)).fetchone()[0]
            conflicts = 0
            for expression, meaning in entries:
                conn.execute(f"INSERT OR IGNORE INTO {table}({column},meaning) VALUES (?,?)", (expression, meaning))
                item_id, previous = conn.execute(f"SELECT id,meaning FROM {table} WHERE {column}=?", (expression,)).fetchone()
                conflicts += previous != meaning
                conn.execute(f"INSERT OR IGNORE INTO {links}({book_column},{item_column}) VALUES (?,?)", (book_id, item_id))
            after = conn.execute(f"SELECT COUNT(*) FROM {links} WHERE {book_column}=?", (book_id,)).fetchone()[0]
        report.update(book_id=book_id, added_links=after-before, total_links=after,
                      preserved_meaning_conflicts=conflicts)
        return report
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--kind", choices=TABLES, required=True)
    parser.add_argument("--book", required=True)
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parent / "english_vocab.db")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        result = import_book_csv(args.source, args.kind, args.book, args.db, args.apply)
    except (ValueError, OSError, sqlite3.Error, csv.Error) as exc:
        parser.exit(2, f"Import failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
