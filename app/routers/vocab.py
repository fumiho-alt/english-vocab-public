from fastapi import APIRouter,HTTPException
from app.services.vocab import (list_words_by_book,list_vocab_books,)
from app.schemas.vocab import (VocabBookCreate,VocabBookResponse,MessageResponse)
from app.services.vocab import add_vocab_book
from app.services.vocab import remove_vocab_book
from app.services.vocab import list_phrase_books
from app.schemas.vocab import PhraseBookResponse
router=APIRouter()
@router.get("/vocab-books/{book_id}/words")
def get_words(book_id: int):
    words=list_words_by_book(book_id)
    return words
@router.get("/vocab-books",response_model=list[VocabBookResponse])
def get_vocab_books():
    books=list_vocab_books()
    return books
@router.post("/vocab-books")
def create_vocab_book(
    vocab_book:VocabBookCreate
):
    result=add_vocab_book(
        vocab_book.name
    )
    return result
@router.delete("/vocab-books/{book_id}",response_model=MessageResponse)
def delete_vocab(book_id: int):
    result=remove_vocab_book(book_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Vocabulary book not found"
        )
    return result


@router.get("/phrase-books", response_model=list[PhraseBookResponse])
def get_phrase_books():
    return list_phrase_books()
