"""
dao/proposal_dao.py — Civic Planner AI
=============================================================
Data-access layer for the ``proposals`` table.

Every public function accepts / returns plain dicts so that the
DAO stays decoupled from Pydantic (serialization belongs in the
route layer).
=============================================================
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from dao.db import get_db

logger = logging.getLogger(__name__)


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def _row_to_dict(row) -> dict[str, Any]:
    """Convert a sqlite3.Row to a plain dict, expanding JSON blobs."""
    d = dict(row)
    for json_col in ("nearby_facilities", "geo_context", "ai_report", "evidence_used"):
        if json_col in d and isinstance(d[json_col], str):
            try:
                d[json_col] = json.loads(d[json_col])
            except (json.JSONDecodeError, TypeError):
                d[json_col] = {} if json_col in ("geo_context", "ai_report") else []
    return d


# -------------------------------------------------------------------
# CRUD
# -------------------------------------------------------------------

def create_proposal(data: dict[str, Any]) -> dict[str, Any]:
    """Insert a new proposal row and return it (with its generated id)."""
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO proposals (
            latitude, longitude, address, project_type, budget, objective,
            score_accessibility, score_community_benefit,
            score_environmental_impact, score_traffic_impact,
            score_economic_impact, score_cost_effectiveness,
            suitability, confidence,
            risk_level, recommendation, reason, alternative_suggestion,
            ai_report, evidence_used, nearby_facilities, geo_context, status
        ) VALUES (
            :latitude, :longitude, :address, :project_type, :budget, :objective,
            :score_accessibility, :score_community_benefit,
            :score_environmental_impact, :score_traffic_impact,
            :score_economic_impact, :score_cost_effectiveness,
            :suitability, :confidence,
            :risk_level, :recommendation, :reason, :alternative_suggestion,
            :ai_report, :evidence_used, :nearby_facilities, :geo_context, :status
        )
        """,
        {
            "latitude": data["latitude"],
            "longitude": data["longitude"],
            "address": data.get("address", ""),
            "project_type": data["project_type"],
            "budget": data["budget"],
            "objective": data.get("objective"),
            "score_accessibility": data.get("score_accessibility"),
            "score_community_benefit": data.get("score_community_benefit"),
            "score_environmental_impact": data.get("score_environmental_impact"),
            "score_traffic_impact": data.get("score_traffic_impact"),
            "score_economic_impact": data.get("score_economic_impact"),
            "score_cost_effectiveness": data.get("score_cost_effectiveness"),
            "suitability": data.get("suitability"),
            "confidence": data.get("confidence"),
            "risk_level": data.get("risk_level"),
            "recommendation": data.get("recommendation"),
            "reason": data.get("reason"),
            "alternative_suggestion": data.get("alternative_suggestion"),
            "ai_report": json.dumps(
                data.get("ai_report"), ensure_ascii=False
            ) if data.get("ai_report") is not None else None,
            "evidence_used": json.dumps(
                data.get("evidence_used", []), ensure_ascii=False
            ),
            "nearby_facilities": json.dumps(
                data.get("nearby_facilities", []), ensure_ascii=False
            ),
            "geo_context": json.dumps(
                data.get("geo_context", {}), ensure_ascii=False
            ),
            "status": data.get("status", "pending"),
        },
    )
    db.commit()
    proposal_id = cursor.lastrowid
    logger.info("Created proposal id=%s", proposal_id)
    return get_proposal_by_id(proposal_id)  # type: ignore[return-value]


def get_proposal_by_id(proposal_id: int) -> Optional[dict[str, Any]]:
    """Return a single proposal dict or None."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM proposals WHERE id = ?", (proposal_id,)
    ).fetchone()
    return _row_to_dict(row) if row else None


def get_all_proposals(
    *,
    project_type: Optional[str] = None,
    recommendation: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Return proposals, optionally filtered, newest first."""
    clauses: list[str] = []
    params: list[Any] = []

    if project_type:
        clauses.append("project_type = ?")
        params.append(project_type)
    if recommendation:
        clauses.append("recommendation = ?")
        params.append(recommendation)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    query = f"SELECT * FROM proposals {where} ORDER BY created_at DESC"

    db = get_db()
    rows = db.execute(query, params).fetchall()
    return [_row_to_dict(r) for r in rows]


def delete_proposal(proposal_id: int) -> bool:
    """Delete a proposal by id. Returns True if a row was removed."""
    db = get_db()
    cursor = db.execute("DELETE FROM proposals WHERE id = ?", (proposal_id,))
    db.commit()
    deleted = cursor.rowcount > 0
    if deleted:
        logger.info("Deleted proposal id=%s", proposal_id)
    return deleted


def get_summary_stats() -> dict[str, Any]:
    """Compute aggregate dashboard numbers from the proposals table."""
    db = get_db()

    total = db.execute("SELECT COUNT(*) AS c FROM proposals").fetchone()["c"]
    highly_recommended = _count_by_column("recommendation", "Highly Recommended")
    recommended = _count_by_column("recommendation", "Recommended")
    needs_study = _count_by_column("recommendation", "Needs Further Study")
    not_recommended = _count_by_column("recommendation", "Not Recommended")

    avg_row = db.execute(
        """
        SELECT
            COALESCE(ROUND(AVG(suitability), 1), 0) AS avg_suit,
            COALESCE(ROUND(AVG(score_accessibility), 1), 0) AS avg_accessibility,
            COALESCE(ROUND(AVG(confidence), 1), 0) AS avg_confidence
        FROM proposals
        """
    ).fetchone()
    avg_suit: float = avg_row["avg_suit"]
    avg_accessibility: float = avg_row["avg_accessibility"]
    avg_confidence: float = avg_row["avg_confidence"]

    # Determine dominant risk level.
    risk_rows = db.execute(
        """
        SELECT risk_level, COUNT(*) AS cnt
        FROM proposals
        WHERE risk_level IS NOT NULL
        GROUP BY risk_level
        ORDER BY cnt DESC
        LIMIT 1
        """
    ).fetchone()
    avg_risk = risk_rows["risk_level"].capitalize() if risk_rows else "N/A"

    return {
        "total_proposals": total,
        "highly_recommended": highly_recommended,
        "recommended": recommended,
        "needs_further_study": needs_study,
        "not_recommended": not_recommended,
        "approved": highly_recommended + recommended,
        "approved_with_modification": 0,
        "needs_revision": needs_study,
        "rejected": not_recommended,
        "avg_suitability": avg_suit,
        "avg_accessibility": avg_accessibility,
        "avg_confidence": avg_confidence,
        "avg_risk_label": avg_risk,
    }


def get_dashboard_charts() -> dict[str, Any]:
    """Return Chart.js-ready aggregates computed from SQLite rows."""
    proposals = get_all_proposals()

    type_labels = {
        "bus_stop": "Bus Stop",
        "community_library": "Library",
        "park": "Park",
        "ev_charging": "EV Charging",
        "healthcare_center": "Healthcare",
        "metro_station": "Metro",
    }
    return {
        "by_type": _distribution(
            proposals,
            "project_type",
            list(type_labels.keys()),
            label_map=type_labels,
        ),
        "risk_distribution": _distribution(
            proposals,
            "risk_level",
            ["Low", "Medium", "High"],
        ),
        "community_benefit": _distribution(
            proposals,
            "score_community_benefit",
            ["Very High", "High", "Medium", "Low"],
        ),
        "recommendation_distribution": _distribution(
            proposals,
            "recommendation",
            [
                "Highly Recommended",
                "Recommended",
                "Needs Further Study",
                "Not Recommended",
            ],
        ),
    }


def _count_by_column(column: str, value: str) -> int:
    db = get_db()
    row = db.execute(
        f"SELECT COUNT(*) AS c FROM proposals WHERE {column} = ?",
        (value,),
    ).fetchone()
    return int(row["c"])


def _distribution(
    rows: list[dict[str, Any]],
    key: str,
    order: list[str],
    *,
    label_map: Optional[dict[str, str]] = None,
) -> dict[str, list[Any]]:
    counts = {item: 0 for item in order}
    for row in rows:
        value = row.get(key)
        if value in counts:
            counts[value] += 1
    return {
        "labels": [label_map.get(item, item) if label_map else item for item in order],
        "data": [counts[item] for item in order],
    }
