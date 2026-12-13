"""CSV view of the existing analysis result; no second analysis or DB writes."""
import csv
import io
import json

COLUMNS = ["type", "expression", "text", "frequency", "book_ids", "book_names",
           "start_char", "end_char", "covered_count", "target_count", "coverage"]


def _cell(value):
    if isinstance(value, str):
        stripped = value.lstrip(" \t\r\n")
        if stripped.startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
            return "'" + value
    return value


def analysis_csv(data):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS)
    writer.writeheader()

    def write(kind, expression="", sources=(), **values):
        row = dict(type=kind, expression=expression, **values)
        row["book_ids"] = json.dumps([s["id"] for s in sources])
        row["book_names"] = json.dumps([s["name"] for s in sources], ensure_ascii=False)
        writer.writerow({key: _cell(value) for key, value in row.items()})

    write("overall", covered_count=data["covered_count"],
          target_count=data["target_count"], coverage=data["coverage"])
    for kind, key in [("vocab_book", "vocab_book_coverages"),
                      ("phrase_book", "phrase_book_coverages")]:
        for book in data[key]:
            write(kind, book["name"], [book], covered_count=book["covered_count"],
                  target_count=data["target_count"], coverage=book["coverage"])
    for kind, frequency_key, source_key in [
        ("expected_word", "expected_word_frequency", "word_sources"),
        ("unknown_word", "unknown_word_frequency", "word_sources"),
        ("phrase", "phrase_frequency", "phrase_sources"),
    ]:
        for expression, frequency in sorted(data[frequency_key].items()):
            write(kind, expression, data[source_key].get(expression, []), frequency=frequency)
    for match in data["phrase_matches"]:
        write("phrase_match", match["phrase"], data["phrase_sources"].get(match["phrase"], []),
              text=match["text"], start_char=match["start_char"], end_char=match["end_char"])
    return "\ufeff" + stream.getvalue()
