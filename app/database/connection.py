import sqlite3
import os
from pathlib import Path

DB_PATH = os.environ.get("ENGLISH_DB_PATH", str(Path(__file__).resolve().parents[2] / "english_vocab.db"))


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
