"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DEFAULT_DATA_DIR = BASE_DIR / "data"


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    db_path: Path
    max_body_bytes: int
    max_expression_len: int
    history_limit: int
    decimal_precision: int
    log_level: str
    cors_origin: str

    @classmethod
    def from_env(cls) -> "Settings":
        db_raw = os.getenv("CALC_DB_PATH", str(DEFAULT_DATA_DIR / "calculator.db"))
        return cls(
            host=os.getenv("CALC_HOST", "127.0.0.1"),
            port=int(os.getenv("CALC_PORT", "8080")),
            db_path=Path(db_raw),
            max_body_bytes=int(os.getenv("CALC_MAX_BODY_BYTES", "65536")),
            max_expression_len=int(os.getenv("CALC_MAX_EXPR_LEN", "512")),
            history_limit=int(os.getenv("CALC_HISTORY_LIMIT", "500")),
            decimal_precision=int(os.getenv("CALC_DECIMAL_PRECISION", "50")),
            log_level=os.getenv("CALC_LOG_LEVEL", "INFO").upper(),
            cors_origin=os.getenv("CALC_CORS_ORIGIN", "*"),
        )
