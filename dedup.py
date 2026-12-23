"""Journal local des publications par tableau et URL."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username:
        raise ValueError("URL d’article HTTP(S) invalide.")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_")]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/",
                       urlencode(sorted(query)), ""))


class Journal:
    def __init__(self, path: str, *, read_only: bool = False):
        self.path = Path(path)
        self.db = None
        if read_only:
            if self.path.exists():
                self.db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=15)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS pins (board TEXT NOT NULL, url TEXT NOT NULL, "
            "state TEXT NOT NULL, pin_id TEXT, PRIMARY KEY (board, url))"
        )
        self.db.commit()

    def seen(self, board: str, url: str) -> bool:
        if self.db is None:
            return False
        return self.db.execute("SELECT 1 FROM pins WHERE board=? AND url=?",
                               (board, canonical_url(url))).fetchone() is not None

    def reserve(self, board: str, url: str) -> bool:
        if self.db is None:
            raise RuntimeError("Journal indisponible en lecture seule.")
        try:
            with self.db:
                self.db.execute("INSERT INTO pins VALUES (?, ?, 'pending', NULL)",
                                (board, canonical_url(url)))
        except sqlite3.IntegrityError:
            return False
        return True

    def finish(self, board: str, url: str, pin_id: str) -> None:
        with self.db:
            self.db.execute("UPDATE pins SET state='published', pin_id=? WHERE board=? AND url=?",
                            (pin_id, board, canonical_url(url)))

    def release(self, board: str, url: str) -> None:
        with self.db:
            self.db.execute("DELETE FROM pins WHERE board=? AND url=? AND state='pending'",
                            (board, canonical_url(url)))

    def uncertain(self, board: str, url: str) -> None:
        with self.db:
            self.db.execute("UPDATE pins SET state='unknown' WHERE board=? AND url=?",
                            (board, canonical_url(url)))

    def close(self) -> None:
        if self.db is not None:
            self.db.close()
