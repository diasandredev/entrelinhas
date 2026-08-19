import hashlib
import sqlite3
import threading
from pathlib import Path
from typing import Optional


class TranslationCache:
    """Persistent SQLite-based translation cache manager with concurrency support (WAL mode)."""

    def __init__(self, db_path: str = ".translation_cache.db"):
        self.db_path = Path(db_path).resolve()
        self.lock = threading.Lock()
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Creates a database connection configured with extended timeout and WAL mode."""
        conn = sqlite3.connect(self.db_path, timeout=60.0)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def _init_db(self):
        """Initializes the SQLite cache table and runs necessary schema migrations."""
        with self.lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS translations (
                        hash_key TEXT PRIMARY KEY,
                        source_text TEXT NOT NULL,
                        target_lang TEXT NOT NULL,
                        model TEXT NOT NULL,
                        translated_text TEXT NOT NULL,
                        slug TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                cursor.execute("PRAGMA table_info(translations)")
                columns = [info[1] for info in cursor.fetchall()]
                if "slug" not in columns:
                    cursor.execute("ALTER TABLE translations ADD COLUMN slug TEXT")

                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_translations_hash
                    ON translations (hash_key)
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_translations_slug
                    ON translations (slug)
                    """
                )
                conn.commit()

    @staticmethod
    def compute_hash(text: str, target_lang: str, model: str) -> str:
        """Generates a unique SHA-256 hash for the source text, target language, and model."""
        payload = f"{text.strip()}||{target_lang.strip().lower()}||{model.strip().lower()}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, text: str, target_lang: str, model: str) -> Optional[str]:
        """Retrieves cached translation if it exists."""
        if not text.strip():
            return text
        hash_key = self.compute_hash(text, target_lang, model)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT translated_text FROM translations WHERE hash_key = ?",
                (hash_key,),
            )
            row = cursor.fetchone()
            if row:
                return row[0]
        return None

    def set(self, text: str, target_lang: str, model: str, translated_text: str, slug: Optional[str] = None):
        """Saves translation to cache, optionally associating it with a book slug."""
        if not text.strip() or not translated_text.strip():
            return
        hash_key = self.compute_hash(text, target_lang, model)
        with self.lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO translations
                    (hash_key, source_text, target_lang, model, translated_text, slug)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (hash_key, text.strip(), target_lang.strip(), model.strip(), translated_text.strip(), slug),
                )
                conn.commit()

    def count_matching_hashes(self, hashes: list[str]) -> int:
        """Counts how many of the provided hashes already exist in the cache."""
        if not hashes:
            return 0
        with self._get_connection() as conn:
            cursor = conn.cursor()
            placeholders = ",".join(["?"] * len(hashes))
            cursor.execute(
                f"SELECT COUNT(*) FROM translations WHERE hash_key IN ({placeholders})",
                hashes,
            )
            return cursor.fetchone()[0]

    def delete_hashes(self, hashes: list[str]):
        """Deletes specified hashes from the cache database."""
        if not hashes:
            return
        with self.lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                placeholders = ",".join(["?"] * len(hashes))
                cursor.execute(
                    f"DELETE FROM translations WHERE hash_key IN ({placeholders})",
                    hashes,
                )
                conn.commit()

    def clear_slug(self, slug: str):
        """Deletes all cached translations associated with a given book slug."""
        if not slug:
            return
        with self.lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM translations WHERE slug = ?", (slug,))
                conn.commit()

    def count(self) -> int:
        """Returns the total number of cached entries."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM translations")
            return cursor.fetchone()[0]
