"""
routes/health.py — Civic Planner AI
=============================================================
Health-check endpoint — returns server status, DB connectivity,
and an ISO timestamp.  Used by load balancers, Docker health
checks, and the frontend's status indicator.
=============================================================
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, jsonify

from dao.db import get_db

health_bp = Blueprint("health", __name__)


@health_bp.route("/api/health", methods=["GET"])
def health_check():
    """GET /api/health — lightweight liveness probe."""
    db_status = "connected"
    try:
        db = get_db()
        db.execute("SELECT 1")
    except Exception:
        db_status = "disconnected"

    return jsonify({
        "status": "healthy" if db_status == "connected" else "degraded",
        "version": "1.0.0",
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
