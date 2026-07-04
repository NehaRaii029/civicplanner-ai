"""
services/gemini_service.py - Civic Planner AI
=============================================================
Gemini Decision Intelligence Engine.

The service sends only planner inputs and OSM-derived GeoContext
to the Gemini Developer API, validates strict JSON output, retries
invalid responses, and returns a normalized decision report.
=============================================================
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Literal, Optional

from flask import current_app
from pydantic import BaseModel, Field, ValidationError, field_validator

from models.schemas import AnalyzeRequest, GeoContext

logger = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
ANALYZE_PROMPT = "analyze_prompt.txt"

RECOMMENDATIONS = {
    "Highly Recommended",
    "Recommended",
    "Needs Further Study",
    "Not Recommended",
}


class GeminiServiceError(RuntimeError):
    """Raised when Gemini cannot produce a valid decision report."""


class GeminiDecisionReport(BaseModel):
    suitability_score: int = Field(..., ge=0, le=100, alias="suitabilityScore")
    accessibility_score: int = Field(..., ge=0, le=100, alias="accessibilityScore")
    community_benefit: str = Field(..., min_length=1, alias="communityBenefit")
    traffic_impact: str = Field(..., min_length=1, alias="trafficImpact")
    environmental_impact: str = Field(..., min_length=1, alias="environmentalImpact")
    economic_impact: str = Field(..., min_length=1, alias="economicImpact")
    risk_level: Literal["low", "medium", "high"] = Field(..., alias="riskLevel")
    cost_effectiveness: str = Field(..., min_length=1, alias="costEffectiveness")
    recommendation: Literal[
        "Highly Recommended",
        "Recommended",
        "Needs Further Study",
        "Not Recommended",
    ]
    reason: str = Field(..., min_length=1)
    evidence_used: list[str] = Field(default_factory=list, alias="evidenceUsed")
    alternative_suggestion: str = Field(..., min_length=1, alias="alternativeSuggestion")
    confidence_score: int = Field(..., ge=0, le=100, alias="confidenceScore")

    model_config = {
        "populate_by_name": True,
        "extra": "forbid",
    }

    @field_validator("evidence_used")
    @classmethod
    def evidence_items_must_be_text(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def analyze_with_gemini(
    planner_input: AnalyzeRequest,
    geo_context: GeoContext,
) -> dict[str, Any]:
    """Analyze a civic proposal using the Gemini Developer API."""
    allowed_evidence = build_allowed_evidence(planner_input, geo_context)
    prompt = _load_prompt(ANALYZE_PROMPT)
    request_payload = {
        "plannerInput": planner_input.model_dump(mode="json", by_alias=True),
        "geoContext": geo_context.model_dump(mode="json", by_alias=True),
        "allowedEvidenceFacts": allowed_evidence,
    }

    last_error: Optional[Exception] = None
    for attempt in range(1, _max_retries() + 2):
        try:
            raw_text = _generate_json(prompt, request_payload, attempt, last_error)
            report = _parse_and_validate(raw_text, allowed_evidence)
            logger.info(
                "Gemini analysis valid on attempt=%s recommendation=%s score=%s",
                attempt,
                report.recommendation,
                report.suitability_score,
            )
            return report.model_dump(by_alias=True)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logger.warning("Gemini analysis attempt %s failed: %s", attempt, exc)

    raise GeminiServiceError("Gemini did not return valid decision JSON") from last_error


def build_allowed_evidence(
    planner_input: AnalyzeRequest,
    geo_context: GeoContext,
) -> list[str]:
    """Build OSM fact strings Gemini is allowed to cite as evidence."""
    facts: list[str] = []
    project_label = planner_input.project_type.value.replace("_", " ")

    buckets = [
        ("schools", "schools"),
        ("colleges", "colleges"),
        ("hospitals", "hospitals"),
        ("clinics", "clinics"),
        ("parks", "parks"),
        ("bus_stops", "bus stops"),
        ("metro_stations", "metro stations"),
        ("government_buildings", "government buildings"),
        ("roads", "roads"),
        ("similar_facilities", f"existing {project_label} facilities"),
    ]

    for attr, label in buckets:
        facilities = list(getattr(geo_context, attr, []))
        if not facilities:
            if attr == "similar_facilities":
                facts.append(f"No existing {project_label} facility in retrieved OSM context")
            continue

        for radius_m in (500, 1000, 3000):
            count = sum(1 for facility in facilities if facility.distance_m <= radius_m)
            if count:
                radius_label = "1 km" if radius_m == 1000 else f"{radius_m} m"
                if radius_m == 3000:
                    radius_label = "3 km"
                facts.append(f"{count} {label} within {radius_label}")

        nearest = min(facilities, key=lambda item: item.distance_m)
        facts.append(
            f"Nearest {label}: {nearest.name} at {round(nearest.distance_m)} m"
        )

    return _dedupe(facts)


def _generate_json(
    prompt: str,
    request_payload: dict[str, Any],
    attempt: int,
    last_error: Optional[Exception],
) -> str:
    client = _get_client()
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    contents = _build_contents(prompt, request_payload, attempt, last_error)
    config = _generation_config()

    logger.info("Calling Gemini Developer API model=%s attempt=%s", model, attempt)
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    text = getattr(response, "text", None)
    if not text:
        raise GeminiServiceError("Gemini response did not contain text")
    return text.strip()


def _get_client():
    try:
        from google import genai
    except ImportError as exc:
        raise GeminiServiceError(
            "Missing google-genai dependency. Install requirements.txt."
        ) from exc

    api_key = current_app.config.get("GEMINI_API_KEY", "")
    if not api_key:
        raise GeminiServiceError("GEMINI_API_KEY is required")

    return genai.Client(api_key=api_key)


def _generation_config():
    try:
        from google.genai import types
    except ImportError as exc:
        raise GeminiServiceError(
            "Missing google-genai dependency. Install requirements.txt."
        ) from exc

    return types.GenerateContentConfig(
        temperature=float(current_app.config.get("GEMINI_TEMPERATURE", 0.2)),
        max_output_tokens=int(current_app.config.get("GEMINI_MAX_TOKENS", 2048)),
        response_mime_type="application/json",
    )


def _build_contents(
    prompt: str,
    request_payload: dict[str, Any],
    attempt: int,
    last_error: Optional[Exception],
) -> str:
    payload_json = json.dumps(request_payload, ensure_ascii=False, indent=2)
    retry_instruction = ""
    if attempt > 1:
        retry_instruction = (
            "\nPrevious response was invalid. Return only corrected strict JSON. "
            f"Validation error: {last_error}"
        )
    return f"{prompt}{retry_instruction}\n\nINPUT_JSON:\n{payload_json}"


def _parse_and_validate(raw_text: str, allowed_evidence: list[str]) -> GeminiDecisionReport:
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise GeminiServiceError(f"Invalid JSON: {exc}") from exc

    try:
        report = GeminiDecisionReport.model_validate(parsed)
    except ValidationError as exc:
        raise GeminiServiceError(f"Schema validation failed: {exc}") from exc

    invalid_evidence = [
        item for item in report.evidence_used if item not in allowed_evidence
    ]
    if invalid_evidence:
        raise GeminiServiceError(
            "Evidence was not present in allowedEvidenceFacts: "
            + json.dumps(invalid_evidence, ensure_ascii=False)
        )

    return report


def _load_prompt(filename: str) -> str:
    path = PROMPT_DIR / filename
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise GeminiServiceError(f"Unable to load prompt file: {path}") from exc


def _max_retries() -> int:
    return int(current_app.config.get("GEMINI_MAX_RETRIES", 2))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
