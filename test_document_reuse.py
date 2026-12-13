from fastapi.testclient import TestClient
import analyze as analysis_module
import app.services.analyzer as service
from app.main import app
import pytest


def test_one_passage_parse_for_union_and_books(isolated_test_data, monkeypatch):
    original = analysis_module.nlp
    text = "I took care of my dog."
    calls = []

    class CountingPipeline:
        def __call__(self, value, *args, **kwargs):
            if value == text:
                calls.append(value)
            return original(value, *args, **kwargs)

        def __getattr__(self, name):
            return getattr(original, name)

    counting = CountingPipeline()
    monkeypatch.setattr(analysis_module, "nlp", counting)
    monkeypatch.setattr(service, "nlp", counting)
    response = TestClient(app).post("/analyze", json=dict(text=text,
        vocab_book_ids=[isolated_test_data["vocab_book_id"]],
        phrase_book_ids=[isolated_test_data["phrase_book_id"]]))
    assert response.status_code == 200
    assert calls == [text]
    assert response.json()["target_count"] == 3


def test_reused_document_must_match_text():
    with pytest.raises(ValueError, match="parsed document"):
        analysis_module.analyze_text("Different text.", set(), set(), doc=analysis_module.nlp("Original text."))
