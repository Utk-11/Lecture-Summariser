"""SQLite storage for generated lecture notes.

Only the notes and a few facts about the upload (language, file type, size)
are stored. The audio itself and the original file name are never saved.
All queries use ? placeholders so user input is never pasted into SQL.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS summaries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT    NOT NULL,
    language     TEXT    NOT NULL,
    file_type    TEXT    NOT NULL,
    file_size_kb INTEGER NOT NULL,
    notes        TEXT    NOT NULL
);
"""


@contextmanager
def open_db(db_path):
    """Open the database, make sure the table exists, commit, and always close."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def save_summary(db_path, language, file_type, file_size_kb, notes):
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open_db(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO summaries (created_at, language, file_type, file_size_kb, notes) "
            "VALUES (?, ?, ?, ?, ?)",
            (created_at, language, file_type, file_size_kb, notes),
        )
        return cur.lastrowid


def list_summaries(db_path, limit=20):
    """Newest first, without the notes text, so the list stays light."""
    with open_db(db_path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, language, file_type, file_size_kb "
            "FROM summaries ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_summary(db_path, summary_id):
    with open_db(db_path) as conn:
        row = conn.execute(
            "SELECT id, created_at, language, file_type, file_size_kb, notes "
            "FROM summaries WHERE id = ?",
            (summary_id,),
        ).fetchone()
    return dict(row) if row else None


def delete_summary(db_path, summary_id):
    """Returns True if a row was deleted, False if the id did not exist."""
    with open_db(db_path) as conn:
        cur = conn.execute("DELETE FROM summaries WHERE id = ?", (summary_id,))
        return cur.rowcount > 0
