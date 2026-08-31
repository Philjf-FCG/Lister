"""SQLite persistence layer. Kept intentionally simple (stdlib sqlite3, no ORM)."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.config import BACKEND_DIR, get_settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_items TEXT NOT NULL,       -- JSON list of {"source": "local"|"google_photos", "ref": "..."}
    thumbnail_urls TEXT,             -- JSON list of thumbnail URLs, same order as photo_items
    platform TEXT NOT NULL,          -- 'vinted' or 'ebay'
    title TEXT,
    description TEXT,
    price TEXT,
    condition TEXT,
    tags TEXT,
    status TEXT NOT NULL DEFAULT 'draft_pending',
        -- draft_pending -> reviewed_ready -> posted_as_draft -> failed
    error TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _db_path() -> str:
    settings = get_settings()
    path = Path(settings.database_path)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def _migrate_legacy_single_photo_columns(conn: sqlite3.Connection) -> None:
    """Older versions of this app stored one photo per listing in source/photo_ref/
    thumbnail_ref columns. Fold any such rows into the new photo_items/thumbnail_urls
    JSON columns so existing local dev data isn't silently dropped."""
    import json

    columns = {row["name"] for row in conn.execute("PRAGMA table_info(listings)").fetchall()}
    if "source" not in columns or "photo_ref" not in columns:
        return  # already migrated, or a fresh DB that never had the legacy columns
    rows = conn.execute(
        "SELECT id, source, photo_ref, thumbnail_ref FROM listings WHERE photo_items IS NULL"
    ).fetchall()
    for row in rows:
        photo_items = json.dumps([{"source": row["source"], "ref": row["photo_ref"]}])
        thumbnail_url = (
            f"/photos/thumbnail?path={row['thumbnail_ref']}" if row["thumbnail_ref"] else None
        )
        thumbnail_urls = json.dumps([thumbnail_url] if thumbnail_url else [])
        conn.execute(
            "UPDATE listings SET photo_items = ?, thumbnail_urls = ? WHERE id = ?",
            (photo_items, thumbnail_urls, row["id"]),
        )


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(_SCHEMA)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(listings)").fetchall()}
        if "photo_items" not in columns:
            conn.execute("ALTER TABLE listings ADD COLUMN photo_items TEXT")
        if "thumbnail_urls" not in columns:
            conn.execute("ALTER TABLE listings ADD COLUMN thumbnail_urls TEXT")
        _migrate_legacy_single_photo_columns(conn)


@contextmanager
def get_connection():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
