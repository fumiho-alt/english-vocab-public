import csv
import io
import json
import pytest
from fastapi.testclient import TestClient
from app.database import connection
from app.main import app
from app.services.csv_export import analysis_csv

client = TestClient(app)


def payload(data):
    return dict(text="I took care of my dog.", vocab_book_ids=[data["vocab_book_id"]],
                phrase_book_ids=[data["phrase_book_id"]])


@pytest.mark.parametrize("endpoint", ["/analyze", "/analyze/csv"])
@pytest.mark.parametrize("field", ["vocab_book_ids", "phrase_book_ids"])
def test_four_distinct_books_rejected_before_lookup(isolated_test_data, endpoint, field):
    body = payload(isolated_test_data)
    body[field] = [101, 102, 103, 104]
    assert client.post(endpoint, json=body).status_code == 422


@pytest.mark.parametrize("endpoint", ["/analyze", "/analyze/csv"])
def test_duplicate_ids_count_as_one_book(isolated_test_data, endpoint):
    body = payload(isolated_test_data)
    body["vocab_book_ids"] *= 4
    assert client.post(endpoint, json=body).status_code == 200


def test_three_books_of_each_type(isolated_test_data):
    body = payload(isolated_test_data)
    with connection.get_connection() as conn:
        for kind, table in [("vocab", "vocab_books"), ("phrase", "phrase_books")]:
            for i in range(2):
                body[kind+"_book_ids"].append(conn.execute(f"INSERT INTO {table}(name) VALUES (?)", (f"Extra {kind} {i}",)).lastrowid)
    response = client.post("/analyze", json=body)
    assert response.status_code == 200
    assert len(response.json()["vocab_book_coverages"]) == 3
    assert len(response.json()["phrase_book_coverages"]) == 3


def test_csv_equals_json_result(isolated_test_data):
    body = payload(isolated_test_data)
    body["text"] = "I took care of my dog and took care of my cat."
    data = client.post("/analyze", json=body).json()
    response = client.post("/analyze/csv", json=body)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    summary = next(r for r in rows if r["type"] == "overall")
    assert float(summary["coverage"]) == data["coverage"]
    assert int(summary["target_count"]) == data["target_count"]
    phrase = next(r for r in rows if r["type"] == "phrase")
    assert phrase["expression"] == "take care of"
    assert int(phrase["frequency"]) == 2
    assert json.loads(phrase["book_ids"]) == [body["phrase_book_ids"][0]]
    matches = [r for r in rows if r["type"] == "phrase_match"]
    assert len(matches) == 2
    for row, match in zip(matches, data["phrase_matches"]):
        assert row["text"] == body["text"][int(row["start_char"]):int(row["end_char"])] == match["text"]


@pytest.mark.parametrize("body,expected", [
    (dict(text=" ", vocab_book_ids=[1], phrase_book_ids=[]), 422),
    (dict(text="run", vocab_book_ids=[], phrase_book_ids=[]), 422),
    (dict(text="run", vocab_book_ids=[99999], phrase_book_ids=[]), 404),
])
def test_csv_has_same_validation_errors(isolated_test_data, body, expected):
    assert client.post("/analyze/csv", json=body).status_code == expected


def test_csv_handles_quotes_commas_and_formula_cells(isolated_test_data):
    body = payload(isolated_test_data)
    data = client.post("/analyze", json=body).json()
    data["vocab_book_coverages"][0]["name"] = '=SUM(1,2)'
    data["word_sources"]["dog"] = [{"id": 99, "name": '教材,"A"'}]
    rows = list(csv.DictReader(io.StringIO(analysis_csv(data).lstrip("\ufeff"))))
    book = next(r for r in rows if r["type"] == "vocab_book")
    assert book["expression"] == "'=SUM(1,2)"
    word = next(r for r in rows if r["expression"] == "dog")
    assert json.loads(word["book_names"]) == ['教材,"A"']
