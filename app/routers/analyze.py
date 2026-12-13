from fastapi import APIRouter, HTTPException, Response
from app.services.csv_export import analysis_csv

from app.schemas.analyze import AnalyzeRequest, AnalyzeResponse
from app.services.analyzer import analyze_sentence
from app.repositories.vocab import vocab_book_exists, phrase_book_exists

router = APIRouter()


@router.post("/analyze", response_model=AnalyzeResponse, response_model_exclude_none=True)
def analyze(request: AnalyzeRequest):
    for book_id in request.vocab_book_ids:
        if not vocab_book_exists(book_id):
            raise HTTPException(status_code=404, detail="Vocab book not found")
    for book_id in request.phrase_book_ids:
        if not phrase_book_exists(book_id):
            raise HTTPException(status_code=404, detail="Phrase book not found")
    return analyze_sentence(
        request.text, request.vocab_book_ids, request.phrase_book_ids,
        exclude_basic_words=request.exclude_basic_words,
    )


@router.post("/analyze/csv", response_class=Response,
             responses={200: {"content": {"text/csv": {}}}})
def export_analysis(request: AnalyzeRequest):
    data = analyze(request)
    return Response(analysis_csv(data), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="analysis.csv"'})
