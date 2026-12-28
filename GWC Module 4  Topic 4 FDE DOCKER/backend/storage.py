"""Thread-safe SQLite persistence for history, memory register, and preferences."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

DEFAULT_PREFERENCES: dict[str, Any] = {
    "theme": "dark",
    "mode": "standard",
    "angle_mode": "DEG",
    "precision": 15,
    "sound": False,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class CalculatorStore:
    """SQLite-backed store with safe parameterized queries."""

    def __init__(self, db_path: Path, history_limit: int = 500) -> None:
        self.db_path = Path(db_path)
        self.history_limit = max(10, history_limit)
        self._lock = threading.RLock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expression TEXT NOT NULL,
                    result TEXT NOT NULL,
                    display TEXT NOT NULL,
                    angle_mode TEXT NOT NULL DEFAULT 'DEG',
                    calc_mode TEXT NOT NULL DEFAULT 'standard',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS kv_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Ensure memory register exists
            self._conn.execute(
                "INSERT OR IGNORE INTO kv_state (key, value, updated_at) VALUES (?, ?, ?)",
                ("memory", "0", _utc_now()),
            )
            for k, v in DEFAULT_PREFERENCES.items():
                self._conn.execute(
                    "INSERT OR IGNORE INTO kv_state (key, value, updated_at) VALUES (?, ?, ?)",
                    (f"pref:{k}", str(v), _utc_now()),
                )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def ping(self) -> bool:
        with self._lock:
            row = self._conn.execute("SELECT 1").fetchone()
            return bool(row and row[0] == 1)

    # --- history ---
    def add_history(
        self,
        *,
        expression: str,
        result: str,
        display: str,
        angle_mode: str = "DEG",
        calc_mode: str = "standard",
        note: str = "",
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO history (expression, result, display, angle_mode, calc_mode, pinned, note, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (expression, result, display, angle_mode, calc_mode, note, now),
            )
            entry_id = cur.lastrowid
            # Enforce max history limit on unpinned rows
            self._conn.execute(
                """
                DELETE FROM history
                WHERE pinned = 0 AND id NOT IN (
                    SELECT id FROM history WHERE pinned = 0 ORDER BY id DESC LIMIT ?
                )
                """,
                (self.history_limit,),
            )
            row = self._conn.execute("SELECT * FROM history WHERE id = ?", (entry_id,)).fetchone()
        return self._row_to_history(row)

    def list_history(self, *, search: str = "", limit: int = 100) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), self.history_limit))
        with self._lock:
            if search.strip():
                pattern = f"%{search.strip()}%"
                rows = self._conn.execute(
                    """
                    SELECT * FROM history
                    WHERE expression LIKE ? OR result LIKE ? OR note LIKE ?
                    ORDER BY pinned DESC, id DESC
                    LIMIT ?
                    """,
                    (pattern, pattern, pattern, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM history ORDER BY pinned DESC, id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._row_to_history(r) for r in rows]

    def toggle_pin(self, entry_id: int, pinned: bool | None = None) -> dict[str, Any] | None:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT * FROM history WHERE id = ?", (entry_id,)).fetchone()
            if not row:
                return None
            new_val = (0 if row["pinned"] else 1) if pinned is None else (1 if pinned else 0)
            self._conn.execute("UPDATE history SET pinned = ? WHERE id = ?", (new_val, entry_id))
            updated = self._conn.execute("SELECT * FROM history WHERE id = ?", (entry_id,)).fetchone()
        return self._row_to_history(updated)

    def delete_history_item(self, entry_id: int) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM history WHERE id = ?", (entry_id,))
            return cur.rowcount > 0

    def clear_history(self, keep_pinned: bool = False) -> int:
        with self._lock, self._conn:
            if keep_pinned:
                cur = self._conn.execute("DELETE FROM history WHERE pinned = 0")
            else:
                cur = self._conn.execute("DELETE FROM history")
            return cur.rowcount

    def count_history(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM history").fetchone()
            return int(row[0]) if row else 0

    # --- memory register ---
    def get_memory(self) -> str:
        with self._lock:
            row = self._conn.execute("SELECT value FROM kv_state WHERE key = 'memory'").fetchone()
            return row["value"] if row else "0"

    def update_memory(self, action: str, value: str = "0") -> str:
        act = action.upper().strip()
        with self._lock, self._conn:
            current_raw = self.get_memory()
            try:
                cur = Decimal(current_raw)
            except InvalidOperation:
                cur = Decimal(0)
            try:
                operand = Decimal(str(value).strip())
            except InvalidOperation as exc:
                raise ValueError(f"Invalid memory operand '{value}'.") from exc

            if act == "MC" or act == "CLEAR":
                new_val = Decimal(0)
            elif act == "MS" or act == "SET":
                new_val = operand
            elif act == "M+" or act == "ADD":
                new_val = cur + operand
            elif act == "M-" or act == "SUB":
                new_val = cur - operand
            elif act == "MR" or act == "GET":
                new_val = cur
            else:
                raise ValueError(f"Unknown memory action '{action}'.")

            text = format(new_val.normalize(), "f") if not new_val.is_zero() else "0"
            if "." in text:
                text = text.rstrip("0").rstrip(".")
            self._conn.execute(
                """
                INSERT INTO kv_state (key, value, updated_at)
                VALUES ('memory', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (text, _utc_now()),
            )
            return text

    # --- preferences ---
    def get_preferences(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT key, value FROM kv_state WHERE key LIKE 'pref:%'"
            ).fetchall()
        prefs = dict(DEFAULT_PREFERENCES)
        for row in rows:
            k = row["key"].removeprefix("pref:")
            v = row["value"]
            if k == "precision":
                try:
                    prefs[k] = int(v)
                except ValueError:
                    prefs[k] = DEFAULT_PREFERENCES["precision"]
            elif k == "sound":
                prefs[k] = v.lower() in ("true", "1", "yes")
            else:
                prefs[k] = v
        return prefs

    def update_preferences(self, updates: dict[str, Any]) -> dict[str, Any]:
        allowed_themes = {"dark", "light", "emerald", "aurora"}
        allowed_modes = {"standard", "scientific", "graph", "solver", "programmer", "converter"}
        allowed_angles = {"DEG", "RAD", "GRAD"}

        with self._lock, self._conn:
            for k, v in updates.items():
                if k == "theme" and str(v) in allowed_themes:
                    val = str(v)
                elif k == "mode" and str(v) in allowed_modes:
                    val = str(v)
                elif k == "angle_mode" and str(v).upper() in allowed_angles:
                    val = str(v).upper()
                elif k == "precision":
                    p = max(2, min(int(v), 30))
                    val = str(p)
                elif k == "sound":
                    val = "true" if bool(v) else "false"
                else:
                    continue
                self._conn.execute(
                    """
                    INSERT INTO kv_state (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (f"pref:{k}", val, _utc_now()),
                )
        return self.get_preferences()

    @staticmethod
    def _row_to_history(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "expression": row["expression"],
            "result": row["result"],
            "display": row["display"],
            "angle_mode": row["angle_mode"],
            "calc_mode": row["calc_mode"],
            "pinned": bool(row["pinned"]),
            "note": row["note"],
            "created_at": row["created_at"],
        }
