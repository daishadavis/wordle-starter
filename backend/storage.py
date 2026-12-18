"""SQLite-backed persistence for games."""

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).parent / "data" / "wordle.db"


@dataclass
class Game:
    id: str
    word_length: int
    max_guesses: int
    answer: str
    status: str  # "in_progress" | "won" | "lost"
    created_at: str
    updated_at: str
    guesses: list[str] = field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GameStore:
    def __init__(self, db_path: str | os.PathLike | None = None):
        self.db_path = str(db_path or os.environ.get("WORDLE_DB_PATH") or DEFAULT_DB_PATH)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS games (
                    id          TEXT PRIMARY KEY,
                    word_length INTEGER NOT NULL,
                    max_guesses INTEGER NOT NULL,
                    answer      TEXT NOT NULL,
                    status      TEXT NOT NULL,
                    guesses     TEXT NOT NULL DEFAULT '[]',
                    created_at  TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                )
                """
            )

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:  # commits on success, rolls back on error
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _row_to_game(row: sqlite3.Row) -> Game:
        data = dict(row)
        data["guesses"] = json.loads(data["guesses"])
        return Game(**data)

    def create(self, word_length: int, answer: str) -> Game:
        now = _now()
        game = Game(
            id=uuid.uuid4().hex,
            word_length=word_length,
            max_guesses=word_length + 1,
            answer=answer,
            status="in_progress",
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO games (id, word_length, max_guesses, answer, status, guesses,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (game.id, game.word_length, game.max_guesses, game.answer, game.status,
                 json.dumps(game.guesses), game.created_at, game.updated_at),
            )
        return game

    def get(self, game_id: str) -> Game | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        return self._row_to_game(row) if row else None

    def list(self) -> list[Game]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM games ORDER BY created_at DESC").fetchall()
        return [self._row_to_game(r) for r in rows]

    def save_guesses(self, game: Game, expected_count: int) -> bool:
        """Persist guesses/status. Returns False if another request already
        added a guess (optimistic concurrency on the guess count)."""
        game.updated_at = _now()
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE games SET guesses = ?, status = ?, updated_at = ?"
                " WHERE id = ? AND json_array_length(guesses) = ?",
                (json.dumps(game.guesses), game.status, game.updated_at, game.id, expected_count),
            )
        return cur.rowcount == 1

    def delete(self, game_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
        return cur.rowcount == 1
