from app.database.connection import get_connection


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vocab_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL UNIQUE,
            meaning TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vocab_book_words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vocab_book_id INTEGER NOT NULL,
            word_id INTEGER NOT NULL,
            page INTEGER,
            level TEXT,
            FOREIGN KEY (vocab_book_id) REFERENCES vocab_books(id),
            FOREIGN KEY (word_id) REFERENCES words(id),
            UNIQUE (vocab_book_id, word_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phrase_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phrases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phrase TEXT NOT NULL UNIQUE,
            meaning TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phrase_book_phrases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phrase_book_id INTEGER NOT NULL,
            phrase_id INTEGER NOT NULL,
            page INTEGER,
            level TEXT,
            FOREIGN KEY (phrase_book_id) REFERENCES phrase_books(id),
            FOREIGN KEY (phrase_id) REFERENCES phrases(id),
            UNIQUE (phrase_book_id, phrase_id)
        )
    """)

    # A number belongs to a textbook entry, not to a global expression.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phrase_book_entries (
            phrase_book_id INTEGER NOT NULL,
            entry_number INTEGER NOT NULL CHECK(entry_number > 0),
            phrase_id INTEGER NOT NULL,
            PRIMARY KEY (phrase_book_id, entry_number),
            FOREIGN KEY (phrase_book_id, phrase_id)
                REFERENCES phrase_book_phrases(phrase_book_id, phrase_id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
