"""
routes/dashboard.py — Civic Planner AI
=============================================================
Dashboard aggregate endpoints.

GET /api/dashboard/summary
  → { total_proposals, approved, needs_revision, … }
=============================================================
"""

from __future__ import annotations

from flask import Blueprint, jsonify

from dao.proposal_dao import get_summary_stats

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/api/dashboard/summary", methods=["GET"])
def dashboard_summary():
    """Return aggregate statistics across all proposals."""
    stats = get_summary_stats()
    return jsonify(stats)
