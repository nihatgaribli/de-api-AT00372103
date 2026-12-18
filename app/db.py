"""SQLite access: one connection per request, schema applied on start.

Every query uses '?' placeholders: values never go into the SQL text,
so a value like "1; DROP TABLE readings" is only a value (see week 3, SQL injection).
"""
import sqlite3
from collections.abc import Iterator

from app import config as C


def connect(path=None) -> sqlite3.Connection:
    path = path or C.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(C.SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()


def get_conn() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: opens a connection for one request and always closes it."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
