"""Import original textbook labels without discarding complex entries.

Default: audit only. --apply is required to write a database. Import is atomic;
validation happens before connecting, and existing meanings are never overwritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

from openpyxl import load_workbook


PROJECT_DIR = Path(__file__).resolve().parent


def read_entries(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook["Sheet1"]
        entries = []
        numbers = set()
        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), 2):
            number, phrase, meaning = row[1], row[3], row[4]
            if number in (None, "-"):
                continue
            if not isinstance(number, int) or isinstance(number, bool) or number < 1:
                raise ValueError(f"Invalid item number at row {row_number}")
            if number in numbers:
                raise ValueError(f"Duplicate item number at row {row_number}")
            if not isinstance(phrase, str) or not phrase.strip():
                raise ValueError(f"Missing phrase at row {row_number}")
            if not isinstance(meaning, str) or not meaning.strip():
                raise ValueError(f"Missing meaning at row {row_number}")
            numbers.add(number)
            entries.append({"number": number, "row": row_number,
                            "phrase": phrase.strip(), "meaning": meaning.strip()})
        if not entries:
            raise ValueError("No numbered entries")
        if len({entry["phrase"] for entry in entries}) != len(entries):
            raise ValueError("Duplicate textbook labels need manual review")
        return entries
    finally:
        workbook.close()


def import_entries(entries, db_path, book_name):
    """Existing schema required. Do not create a new DB through a path typo."""
    if not book_name.strip():
        raise ValueError("Book name must not be blank")
    if not entries:
        raise ValueError("No entries to import")
    for entry in entries:
        if not entry["phrase"].strip() or not entry["meaning"].strip():
            raise ValueError("Blank phrase or meaning")
    db_path = Path(db_path).resolve()
    conn = sqlite3.connect(db_path.as_uri() + "?mode=rw", uri=True)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            conn.execute("INSERT OR IGNORE INTO phrase_books(name) VALUES (?)", (book_name,))
            book_id = conn.execute("SELECT id FROM phrase_books WHERE name=?", (book_name,)).fetchone()[0]
            before = conn.execute("SELECT COUNT(*) FROM phrase_book_phrases WHERE phrase_book_id=?", (book_id,)).fetchone()[0]
            for entry in entries:
                phrase, meaning = entry["phrase"], entry["meaning"]
                conn.execute("INSERT OR IGNORE INTO phrases(phrase,meaning) VALUES (?,?)", (phrase, meaning))
                phrase_id = conn.execute("SELECT id FROM phrases WHERE phrase=?", (phrase,)).fetchone()[0]
                conn.execute("INSERT OR IGNORE INTO phrase_book_phrases(phrase_book_id,phrase_id) VALUES (?,?)", (book_id, phrase_id))
            after = conn.execute("SELECT COUNT(*) FROM phrase_book_phrases WHERE phrase_book_id=?", (book_id,)).fetchone()[0]
        return {"book_id": book_id, "before": before, "after": after, "added_links": after - before}
    finally:
        conn.close()


def audit_entries(entries):
    from analyze import nlp
    from phrase_patterns import compile_phrase

    details = []
    for entry in entries:
        compiled = compile_phrase(entry["phrase"], nlp)
        details.append({"number": entry["number"], "row": entry["row"],
                        "phrase": entry["phrase"],
                        "status": "rule_available" if compiled.variants else "unsupported",
                        "reason": compiled.reason,
                        "variants": len(compiled.variants),
                        "representative_verified": False})
    return {"registered_candidate_count": len(entries),
            "rule_available_count": sum(bool(row["variants"]) for row in details),
            "representative_verified_count": 0, "entries": details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT_DIR / "phrases.xlsx")
    parser.add_argument("--db", type=Path, default=PROJECT_DIR / "english_vocab.db")
    parser.add_argument("--book", default="Phrase Book")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    entries = read_entries(args.source)
    report = audit_entries(entries)
    report["source_sha256"] = hashlib.sha256(args.source.read_bytes()).hexdigest()
    report["source"] = str(args.source.resolve())
    report["applied"] = args.apply
    if args.apply:
        report["import"] = import_entries(entries, args.db, args.book)
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "entries"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
