"""
routes/proposals.py — Civic Planner AI
=============================================================
Proposal CRUD + analysis endpoint.

POST   /api/proposals/analyze      — accept location + params,
                                      run OSM geo-context,
                                      save to DB, return context.
GET    /api/proposals               — list (with optional filters).
GET    /api/proposals/<id>          — single proposal detail.
DELETE /api/proposals/<id>          — remove a proposal.
=============================================================
"""

from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from dao import proposal_dao
from models.enums import ProposalStatus
from models.schemas import AnalyzeRequest, GeoContext
from services.gemini_service import GeminiServiceError, analyze_with_gemini
from services.geo_service import build_geo_context, flatten_nearby, get_client

logger = logging.getLogger(__name__)

proposals_bp = Blueprint("proposals", __name__)


@proposals_bp.route("/api/geocode/reverse", methods=["GET"])
def reverse_geocode():
    """Return a human-readable address for map-click coordinates."""
    try:
        lat = float(request.args.get("lat", ""))
        lng = float(request.args.get("lng", ""))
    except ValueError:
        return jsonify({"error": "lat and lng query parameters are required"}), 400

    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify({"error": "lat/lng out of range"}), 422

    try:
        data = get_client().reverse_geocode(lat, lng)
        address = data.get("display_name", f"Location ({lat:.4f}, {lng:.4f})")
    except Exception:
        logger.exception("Reverse geocode endpoint failed")
        address = f"Location ({lat:.4f}, {lng:.4f})"

    return jsonify({
        "address": address,
        "latitude": lat,
        "longitude": lng,
    })


# -------------------------------------------------------------------
# POST /api/proposals/analyze
# -------------------------------------------------------------------

@proposals_bp.route("/api/proposals/analyze", methods=["POST"])
def analyze_proposal():
    """Receive a proposal, gather OSM geo-context, run Gemini, persist,
    and return the complete decision report."""
    # -- Validate input --------------------------------------------------
    body = request.get_json(silent=True)
    if not body:
        return jsonify({"error": "Request body must be valid JSON"}), 400

    try:
        payload = AnalyzeRequest.model_validate(body)
    except ValidationError as exc:
        return jsonify({
            "error": "Validation failed",
            "details": exc.errors(),
        }), 422

    # -- Build geographic context ----------------------------------------
    try:
        geo: GeoContext = build_geo_context(
            lat=payload.latitude,
            lng=payload.longitude,
            project_type=payload.project_type.value,
        )
    except Exception:
        logger.exception("GeoContext build failed")
        geo = GeoContext(
            address=f"Location ({payload.latitude:.4f}, {payload.longitude:.4f})"
        )

    # Flatten into the nearby_facilities list the frontend expects.
    nearby = flatten_nearby(geo)

    # -- Gemini Decision Intelligence ------------------------------------
    try:
        ai_report = analyze_with_gemini(payload, geo)
    except GeminiServiceError as exc:
        logger.exception("Gemini analysis failed")
        return jsonify({
            "error": "AI analysis failed",
            "message": str(exc),
        }), 502
    except Exception:
        logger.exception("Unexpected Gemini analysis failure")
        return jsonify({
            "error": "AI analysis failed",
            "message": "Gemini could not produce a valid decision report.",
        }), 502

    # -- Persist to database ---------------------------------------------
    proposal_data = {
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "address": geo.address,
        "project_type": payload.project_type.value,
        "budget": payload.budget,
        "objective": payload.objective,
        "nearby_facilities": nearby,
        "geo_context": geo.model_dump(by_alias=True),
        "ai_report": ai_report,
        "evidence_used": ai_report["evidenceUsed"],
        "status": ProposalStatus.ANALYZED.value,
        "score_accessibility": ai_report["accessibilityScore"],
        "score_community_benefit": ai_report["communityBenefit"],
        "score_environmental_impact": ai_report["environmentalImpact"],
        "score_traffic_impact": ai_report["trafficImpact"],
        "score_economic_impact": ai_report["economicImpact"],
        "score_cost_effectiveness": ai_report["costEffectiveness"],
        "suitability": ai_report["suitabilityScore"],
        "confidence": ai_report["confidenceScore"],
        "risk_level": ai_report["riskLevel"],
        "recommendation": ai_report["recommendation"],
        "reason": ai_report["reason"],
        "alternative_suggestion": ai_report["alternativeSuggestion"],
    }

    saved = proposal_dao.create_proposal(proposal_data)

    # -- Return response -------------------------------------------------
    return jsonify(_format_proposal(saved)), 201


# -------------------------------------------------------------------
# GET /api/proposals
# -------------------------------------------------------------------

@proposals_bp.route("/api/proposals", methods=["GET"])
def list_proposals():
    """Return all proposals, optionally filtered by project_type and/or
    recommendation query params."""
    project_type = request.args.get("project_type")
    recommendation = request.args.get("recommendation")

    proposals = proposal_dao.get_all_proposals(
        project_type=project_type,
        recommendation=recommendation,
    )

    # Reshape each row into the response format the frontend expects.
    results = [_format_proposal(p) for p in proposals]
    return jsonify(results)


# -------------------------------------------------------------------
# GET /api/proposals/<id>
# -------------------------------------------------------------------

@proposals_bp.route("/api/proposals/<int:proposal_id>", methods=["GET"])
def get_proposal(proposal_id: int):
    """Return a single proposal by ID."""
    proposal = proposal_dao.get_proposal_by_id(proposal_id)
    if proposal is None:
        return jsonify({"error": "Proposal not found"}), 404
    return jsonify(_format_proposal(proposal))


# -------------------------------------------------------------------
# DELETE /api/proposals/<id>
# -------------------------------------------------------------------

@proposals_bp.route("/api/proposals/<int:proposal_id>", methods=["DELETE"])
def delete_proposal(proposal_id: int):
    """Delete a proposal by ID."""
    deleted = proposal_dao.delete_proposal(proposal_id)
    if not deleted:
        return jsonify({"error": "Proposal not found"}), 404
    return jsonify({"message": "Proposal deleted", "id": proposal_id})


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def _format_proposal(row: dict) -> dict:
    """Reshape a DAO row dict into the JSON shape the frontend expects."""
    return {
        "id": row["id"],
        "created_at": row.get("created_at", ""),
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "address": row.get("address", ""),
        "project_type": row["project_type"],
        "budget": row["budget"],
        "objective": row.get("objective"),
        "scores": {
            "accessibility": row.get("score_accessibility") or 0,
            "community_benefit": row.get("score_community_benefit") or 0,
            "environmental_impact": row.get("score_environmental_impact") or 0,
            "traffic_impact": row.get("score_traffic_impact") or 0,
            "economic_impact": row.get("score_economic_impact") or 0,
            "cost_effectiveness": row.get("score_cost_effectiveness") or 0,
            "suitability": row.get("suitability") or 0,
            "confidence": _legacy_confidence(row.get("confidence") or 0),
        },
        "risk_level": row.get("risk_level"),
        "riskLevel": row.get("risk_level"),
        "recommendation": row.get("recommendation"),
        "reason": row.get("reason"),
        "alternative_suggestion": row.get("alternative_suggestion"),
        "alternativeSuggestion": row.get("alternative_suggestion"),
        "ai_report": row.get("ai_report"),
        "aiReport": row.get("ai_report"),
        "evidence_used": row.get("evidence_used", []),
        "evidenceUsed": row.get("evidence_used", []),
        "nearby_facilities": row.get("nearby_facilities", []),
        "geo_context": row.get("geo_context", {}),
        "geoContext": row.get("geo_context", {}),
        "status": row.get("status", "pending"),
    }


def _legacy_confidence(value: float) -> float:
    """Return confidence in the historical 0-1 response scale."""
    return value / 100 if value > 1 else value
