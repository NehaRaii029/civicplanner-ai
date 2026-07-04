"""
models/enums.py — Civic Planner AI
=============================================================
Enumeration types shared across the application.
=============================================================
"""

from __future__ import annotations

from enum import Enum


class ProjectType(str, Enum):
    """Matches the frontend PROJECT_TYPES ids exactly."""

    BUS_STOP = "bus_stop"
    COMMUNITY_LIBRARY = "community_library"
    PARK = "park"
    EV_CHARGING = "ev_charging"
    HEALTHCARE_CENTER = "healthcare_center"
    METRO_STATION = "metro_station"


class Recommendation(str, Enum):
    APPROVE = "approve"
    APPROVE_WITH_MODIFICATION = "approve_with_modification"
    NEEDS_REVISION = "needs_revision"
    REJECT = "reject"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ProposalStatus(str, Enum):
    PENDING = "pending"
    READY_FOR_AI = "ready_for_ai_analysis"
    ANALYZED = "analyzed"
    ERROR = "error"


class FacilityType(str, Enum):
    """OSM-derived facility categories we query."""

    SCHOOL = "school"
    COLLEGE = "college"
    HOSPITAL = "hospital"
    CLINIC = "clinic"
    PARK = "park"
    BUS_STOP = "bus_stop"
    METRO_STATION = "metro_station"
    GOVERNMENT_BUILDING = "government_building"
    MAJOR_ROAD = "major_road"
    SIMILAR_FACILITY = "similar_facility"
