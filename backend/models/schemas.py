"""
models/schemas.py — Civic Planner AI
=============================================================
Pydantic v2 models for request validation and response
serialization.  Every field aligns with the frontend's
CivicAPI contract so the JSON shapes match 1-to-1.
=============================================================
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from models.enums import (
    FacilityType,
    ProjectType,
    ProposalStatus,
    Recommendation,
    RiskLevel,
)


# -------------------------------------------------------------------
# Request schemas
# -------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    """POST /api/proposals/analyze body."""

    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    project_type: ProjectType = Field(..., alias="projectType")
    budget: float = Field(..., gt=0)
    objective: Optional[str] = None

    model_config = {"populate_by_name": True}

    @field_validator("objective", mode="before")
    @classmethod
    def strip_objective(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return v


# -------------------------------------------------------------------
# Nested data objects
# -------------------------------------------------------------------

class NearbyFacility(BaseModel):
    type: str
    name: str
    distance_m: float


class Scores(BaseModel):
    accessibility: float = 0.0
    community_benefit: float = 0.0
    environmental_impact: float = 0.0
    traffic_impact: float = 0.0
    economic_impact: float = 0.0
    cost_effectiveness: float = 0.0
    suitability: float = 0.0
    confidence: float = 0.0


class AIReport(BaseModel):
    suitability_score: int = Field(..., alias="suitabilityScore")
    accessibility_score: int = Field(..., alias="accessibilityScore")
    community_benefit: Literal["Very High", "High", "Medium", "Low"] = Field(..., alias="communityBenefit")
    traffic_impact: Literal["Positive", "Neutral", "Negative"] = Field(..., alias="trafficImpact")
    environmental_impact: Literal["Positive", "Neutral", "Negative"] = Field(..., alias="environmentalImpact")
    economic_impact: Literal["High", "Medium", "Low"] = Field(..., alias="economicImpact")
    risk_level: Literal["Low", "Medium", "High"] = Field(..., alias="riskLevel")
    cost_effectiveness: Literal["High", "Medium", "Low"] = Field(..., alias="costEffectiveness")
    recommendation: Literal[
        "Highly Recommended",
        "Recommended",
        "Needs Further Study",
        "Not Recommended",
    ]
    reason: str
    evidence_used: list[str] = Field(default_factory=list, alias="evidenceUsed")
    alternative_suggestion: str = Field(..., alias="alternativeSuggestion")
    confidence_score: int = Field(..., alias="confidenceScore")

    model_config = {"populate_by_name": True}


class GeoContext(BaseModel):
    """Normalized geographic context returned by the OSM integration."""

    address: str = ""
    schools: list[NearbyFacility] = Field(default_factory=list)
    colleges: list[NearbyFacility] = Field(default_factory=list)
    hospitals: list[NearbyFacility] = Field(default_factory=list)
    clinics: list[NearbyFacility] = Field(default_factory=list)
    parks: list[NearbyFacility] = Field(default_factory=list)
    bus_stops: list[NearbyFacility] = Field(
        default_factory=list, alias="busStops"
    )
    metro_stations: list[NearbyFacility] = Field(
        default_factory=list, alias="metroStations"
    )
    government_buildings: list[NearbyFacility] = Field(
        default_factory=list, alias="governmentBuildings"
    )
    roads: list[NearbyFacility] = Field(default_factory=list)
    similar_facilities: list[NearbyFacility] = Field(
        default_factory=list, alias="similarFacilities"
    )

    model_config = {"populate_by_name": True, "by_alias": True}


# -------------------------------------------------------------------
# Response schemas
# -------------------------------------------------------------------

class AnalyzeResponse(BaseModel):
    """Response for POST /api/proposals/analyze."""

    id: int
    geo_context: GeoContext = Field(..., alias="geoContext")
    ai_report: Optional[AIReport] = Field(None, alias="aiReport")
    status: str = ProposalStatus.ANALYZED.value

    model_config = {"populate_by_name": True, "by_alias": True}


class ProposalResponse(BaseModel):
    """Full proposal representation sent to the frontend."""

    id: int
    created_at: str
    latitude: float
    longitude: float
    address: str
    project_type: str
    budget: float
    objective: Optional[str] = None
    scores: Scores
    risk_level: Optional[str] = None
    recommendation: Optional[str] = None
    reason: Optional[str] = None
    alternative_suggestion: Optional[str] = None
    ai_report: Optional[AIReport] = Field(None, alias="aiReport")
    evidence_used: list[str] = Field(default_factory=list, alias="evidenceUsed")
    nearby_facilities: list[NearbyFacility] = Field(default_factory=list)
    geo_context: Optional[GeoContext] = Field(None, alias="geoContext")
    status: str = ProposalStatus.PENDING.value

    model_config = {"populate_by_name": True}


class DashboardSummary(BaseModel):
    """GET /api/dashboard/summary response."""

    total_proposals: int = 0
    approved: int = 0
    needs_revision: int = 0
    rejected: int = 0
    approved_with_modification: int = 0
    avg_suitability: float = 0.0
    avg_risk_label: str = "N/A"


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    database: str = "connected"
    timestamp: str = ""
