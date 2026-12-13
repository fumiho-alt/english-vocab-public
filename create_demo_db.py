"""Create a NEW synthetic database, without overwriting any existing DB."""
import argparse
import json
from pathlib import Path
from app.database import connection
from database import create_tables
from import_books_csv import import_book_csv


def create_demo_database(output):
    output = Path(output).resolve()
    if output == Path(__file__).resolve().parent / "english_vocab.db":
        raise ValueError("Choose a separate demo database path")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.touch(exist_ok=False)
    previous = connection.DB_PATH
    try:
        connection.DB_PATH = str(output)
        create_tables()
        root = Path(__file__).resolve().parent / "examples"
        reports = []
        for kind, filename, name in [
            ("vocab", "vocab_a.csv", "Demo Vocabulary A"),
            ("vocab", "vocab_b.csv", "Demo Vocabulary B"),
            ("phrase", "phrases_a.csv", "Demo Phrases A"),
            ("phrase", "phrases_b.csv", "Demo Phrases B"),
        ]:
            reports.append(import_book_csv(root / filename, kind, name, output, True))
        return dict(database=str(output), books=reports)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    finally:
        connection.DB_PATH = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = create_demo_database(args.output)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Demo creation failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
