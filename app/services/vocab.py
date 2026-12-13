from app.repositories.vocab import (
    get_words_by_book,
    get_vocab_books,
    get_phrase_books,
    create_vocab_book,
    delete_vocab_book,
)

def add_vocab_book(name: str):
    book_id=create_vocab_book(name)
    return {
        "id":book_id,
        "name":name,
    }
def list_words_by_book(book_id:int):
    rows=get_words_by_book(book_id)
    words=[]
    for row in rows:
        words.append({
            "id":row[0],
            "word":row[1],
            "meaning":row[2],
            "page":row[3],
        })
    return words
def list_vocab_books():
    rows=get_vocab_books()
    books=[]
    for row in rows:
        books.append(
            {"id": row[0],
             "name":row[1],}
        )
    return books
def remove_vocab_book(book_id:int):
    deleted_count=delete_vocab_book(book_id)
    if deleted_count==0:
        return None

    return {
        "message": "deleted"
    }


def list_phrase_books():
    rows = get_phrase_books()
    books = []
    for row in rows:
        books.append({"id": row[0], "name": row[1]})
    return books
