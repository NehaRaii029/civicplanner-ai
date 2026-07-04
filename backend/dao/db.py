"""
dao/db.py — Civic Planner AI
=============================================================
SQLite connection management.

* Connections are stored per-request on Flask's ``g`` object.
* ``init_db()`` reads db/schema.sql and applies it (idempotent
  thanks to IF NOT EXISTS).
* ``close_db()`` is registered as a teardown handler so every
  request releases its connection automatically.
=============================================================
"""

from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from flask import Flask, g

logger = logging.getLogger(__name__)

_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection, creating it lazily."""
    if "db" not in g:
        db_path = g.get("_db_path") or os.environ.get(
            "DATABASE_PATH", str(Path(__file__).resolve().parent.parent / "db" / "civic_planner.db")
        )
        # Ensure parent directory exists.
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL;")
        g.db.execute("PRAGMA foreign_keys=ON;")
    return g.db


def close_db(exc: BaseException | None = None) -> None:  # noqa: ARG001
    """Close the per-request connection (registered as teardown)."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app: Flask) -> None:
    """Create tables from schema.sql if they don't already exist."""
    with app.app_context():
        g._db_path = app.config.get("DATABASE_PATH")
        db = get_db()
        schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
        db.executescript(schema_sql)
        _ensure_proposal_columns(db)
        db.commit()
        close_db()
    logger.info("Database initialized from %s", _SCHEMA_PATH)


def _ensure_proposal_columns(db: sqlite3.Connection) -> None:
    """Apply lightweight additive migrations for existing SQLite files."""
    rows = db.execute("PRAGMA table_info(proposals)").fetchall()
    existing = {row["name"] for row in rows}
    migrations = {
        "ai_report": "ALTER TABLE proposals ADD COLUMN ai_report TEXT",
        "evidence_used": (
            "ALTER TABLE proposals ADD COLUMN evidence_used TEXT NOT NULL DEFAULT '[]'"
        ),
    }
    for column, statement in migrations.items():
        if column not in existing:
            logger.info("Applying SQLite migration: add proposals.%s", column)
            db.execute(statement)


def register_db(app: Flask) -> None:
    """Wire up teardown + run migrations during first startup."""
    app.teardown_appcontext(close_db)

    # Store configured path so get_db can pick it up.
    @app.before_request
    def _inject_db_path() -> None:
        g._db_path = app.config.get("DATABASE_PATH")

    init_db(app)
