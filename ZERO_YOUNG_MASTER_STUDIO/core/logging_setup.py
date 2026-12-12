"""Structured local logging to rotating file + SQLite system_logs."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from memory.database import Database


class SQLiteLogHandler(logging.Handler):
    """Persists log records into SQLite system_logs without leaking secrets."""

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db

    def emit(self, record: logging.LogRecord) -> None:
        try:
            component = getattr(record, "component", record.name)
            project_id = getattr(record, "project_id", None)
            self.db.record_log(
                level=record.levelname,
                component=str(component),
                message=self.format(record),
                project_id=project_id,
            )
        except Exception:
            # Logging handlers must never crash business logic.
            pass


def configure_logging(logs_dir: Path, level: str = "INFO", db: Database | None = None) -> logging.Logger:
    """Configure deterministic local file and optional SQLite logging."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("zero_studio")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")

    file_handler = RotatingFileHandler(
        logs_dir / "zero_studio.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if db is not None:
        sqlite_handler = SQLiteLogHandler(db)
        sqlite_handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(sqlite_handler)

    return logger
