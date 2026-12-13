from app.database.connection import get_connection
def get_vocab_data():
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute("SELECT word,meaning FROM words")
        words=cursor.fetchall()
        word_set={row[0] for row in words}
        cursor.execute("SELECT phrase, meaning FROM phrases")
        phrases = cursor.fetchall()
        phrase_set = {row[0] for row in phrases}

        
        return word_set, phrase_set
def get_words_by_book(book_id:int):
    with get_connection()as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
            SELECT words.id,words.word,words.meaning,vocab_book_words.page
            FROM words
            JOIN vocab_book_words
                ON words.id=vocab_book_words.word_id
            WHERE vocab_book_words.vocab_book_id=?
            ORDER BY words.id
            """,
            (book_id,),
        )
        rows=cursor.fetchall()
    return rows
def get_vocab_books():
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
            select id,name
            from vocab_books
            order by id
            """
        )
        rows=cursor.fetchall()
        return rows
def get_vocab_data_by_book(book_id: int):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
        select words.word
         from words
          join vocab_book_words
           on words.id=vocab_book_words.word_id
            where vocab_book_words.vocab_book_id=?
              """,
              (book_id,)
        )
        rows=cursor.fetchall()
        word_set={row[0] for row in rows}
        return word_set
def get_phrase_data():
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
            select phrase
            from phrases
            """
        )
        rows=cursor.fetchall()
        phrase_set={row[0] for row in rows}
        return phrase_set
def create_vocab_book(name: str):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
            insert into vocab_books(name)
            values(?)
""",(name,)
        )
        conn.commit()
        return cursor.lastrowid

def delete_vocab_book(book_id: int):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            "DELETE FROM vocab_book_words WHERE vocab_book_id = ?", (book_id,)
        )
        cursor.execute(
            """
            delete from vocab_books
            where id =?
            """,
            (book_id,)
        )
        conn.commit()
        return cursor.rowcount
def get_phrase_data_by_book(phrase_book_id: int):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
            select phrases.phrase
            from phrases
            join phrase_book_phrases
            on phrases.id=phrase_book_phrases.phrase_id
            where phrase_book_phrases.phrase_book_id=?
            """,
            (phrase_book_id,)
        )
        rows=cursor.fetchall()
        phrase_set={
            row[0]
            for row in rows
        }
        return phrase_set
def vocab_book_exists(book_id: int):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
        select id
        from vocab_books
        where id=?
        """,
        (book_id,)
        )
        row=cursor.fetchone()
    return row is not None
def phrase_book_exists(phrase_book_id: int):
    with get_connection() as conn:
        cursor=conn.cursor()
        cursor.execute(
            """
        select id
        from phrase_books
        where id=?
        """,
        (phrase_book_id,)
        )
        row=cursor.fetchone()
    return row is not None


def get_phrase_books():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM phrase_books ORDER BY id")
        return cursor.fetchall()
    finally:
        conn.close()
