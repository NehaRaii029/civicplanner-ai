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
import re
from pathlib import Path
from typing import Any, Literal, Optional

from flask import current_app
from pydantic import BaseModel, Field, ValidationError, field_validator

from models.schemas import AnalyzeRequest, GeoContext

logger = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
ANALYZE_PROMPT = "analyze_prompt.txt"
PROJECT_PROMPTS = {
    "community_library": "library_prompt.txt",
    "healthcare_center": "healthcare_prompt.txt",
    "bus_stop": "bus_stop_prompt.txt",
    "metro_station": "metro_prompt.txt",
    "park": "park_prompt.txt",
    "public_park": "park_prompt.txt",
    "ev_charging": "ev_prompt.txt",
    "ev_charging_station": "ev_prompt.txt",
}

SEARCH_RADIUS_LABEL = "search radius"


class GeminiServiceError(RuntimeError):
    """Raised when Gemini cannot produce a valid decision report."""


class GeminiTruncatedResponseError(GeminiServiceError):
    """Raised when Gemini stopped because the output token limit was reached."""

    def __init__(self, finish_reason: str, max_output_tokens: int) -> None:
        super().__init__(
            f"Gemini response stopped with {finish_reason} at "
            f"max_output_tokens={max_output_tokens}"
        )
        self.finish_reason = finish_reason
        self.max_output_tokens = max_output_tokens


class GeminiDecisionReport(BaseModel):
    suitability_score: int = Field(..., ge=0, le=100, alias="suitabilityScore")
    accessibility_score: int = Field(..., ge=0, le=100, alias="accessibilityScore")
    community_benefit: Literal["Very High", "High", "Medium", "Low"] = Field(
        ..., alias="communityBenefit"
    )
    traffic_impact: Literal["Positive", "Neutral", "Negative"] = Field(
        ..., alias="trafficImpact"
    )
    environmental_impact: Literal["Positive", "Neutral", "Negative"] = Field(
        ..., alias="environmentalImpact"
    )
    economic_impact: Literal["High", "Medium", "Low"] = Field(
        ..., alias="economicImpact"
    )
    risk_level: Literal["Low", "Medium", "High"] = Field(..., alias="riskLevel")
    cost_effectiveness: Literal["High", "Medium", "Low"] = Field(
        ..., alias="costEffectiveness"
    )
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
    prompt = _load_prompt(_prompt_for_project(planner_input.project_type.value))
    request_payload = {
        "plannerInput": planner_input.model_dump(mode="json", by_alias=True),
        "geoContext": geo_context.model_dump(mode="json", by_alias=True),
        "allowedEvidenceFacts": allowed_evidence,
    }

    last_error: Optional[Exception] = None
    max_output_tokens = _initial_max_output_tokens()
    for attempt in range(1, _max_retries() + 2):
        try:
            raw_text = _generate_json(
                prompt,
                request_payload,
                attempt,
                last_error,
                max_output_tokens,
            )
            report = _parse_and_validate(raw_text, allowed_evidence)
            logger.info(
                "Gemini analysis valid on attempt=%s recommendation=%s score=%s",
                attempt,
                report.recommendation,
                report.suitability_score,
            )
            return report.model_dump(by_alias=True)
        except GeminiTruncatedResponseError as exc:
            last_error = exc
            max_output_tokens *= 2
            logger.warning(
                "Gemini response truncated on attempt=%s; retrying with max_output_tokens=%s",
                attempt,
                max_output_tokens,
            )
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

        facts.append(f"{len(facilities)} {label} within {SEARCH_RADIUS_LABEL}")

        nearest = min(facilities, key=lambda item: item.distance_m)
        singular_label = label[:-1] if label.endswith("s") else label
        facts.append(
            f"Nearest {singular_label} is {round(nearest.distance_m)} meters away"
        )
        facts.append(f"Nearest {singular_label}: {nearest.name}")

    return _dedupe(facts)


def _generate_json(
    prompt: str,
    request_payload: dict[str, Any],
    attempt: int,
    last_error: Optional[Exception],
    max_output_tokens: int,
) -> str:
    client = _get_client()
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    contents = _build_contents(prompt, request_payload, attempt, last_error)
    config = _generation_config(max_output_tokens=max_output_tokens)

    logger.info(
        "Calling Gemini Developer API model=%s attempt=%s max_output_tokens=%s",
        model,
        attempt,
        max_output_tokens,
    )
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    _log_gemini_response(response)

    finish_reason = _extract_finish_reason(response)
    logger.info("Gemini finish_reason=%s", finish_reason or "unknown")
    text = _extract_generated_text(response)
    logger.debug("Complete generated Gemini text: %s", text)
    if not text:
        raise GeminiServiceError("Gemini response did not contain text")

    if finish_reason == "MAX_TOKENS":
        raise GeminiTruncatedResponseError(finish_reason, max_output_tokens)

    return text.strip()


def _get_client():
    try:
        from google import genai
    except ImportError as exc:
        raise GeminiServiceError(
            "Missing google-genai dependency. Install requirements.txt."
        ) from exc

    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise GeminiServiceError("A valid GEMINI_API_KEY is required")

    return genai.Client(api_key=api_key)


def _generation_config(max_output_tokens: Optional[int] = None):
    try:
        from google.genai import types
    except ImportError as exc:
        raise GeminiServiceError(
            "Missing google-genai dependency. Install requirements.txt."
        ) from exc

    token_limit = max_output_tokens or _initial_max_output_tokens()
    return types.GenerateContentConfig(
        temperature=float(current_app.config.get("GEMINI_TEMPERATURE", 0.2)),
        max_output_tokens=token_limit,
        response_mime_type="application/json",
    )


def _initial_max_output_tokens() -> int:
    configured = int(current_app.config.get("GEMINI_MAX_TOKENS", 4096))
    return max(configured, 4096)


def _log_gemini_response(response: Any) -> None:
    candidates = getattr(response, "candidates", None)
    first_candidate = candidates[0] if candidates else None
    logger.debug("Full Gemini response object: %s", response)
    logger.debug("Gemini response.text: %s", getattr(response, "text", None))
    logger.debug("Gemini response.candidates: %s", candidates)
    logger.debug(
        "Gemini response.candidates[0].finish_reason: %s",
        getattr(first_candidate, "finish_reason", None),
    )
    logger.debug(
        "Gemini response.candidates[0].content: %s",
        getattr(first_candidate, "content", None),
    )
    logger.debug(
        "Gemini response.usage_metadata: %s",
        getattr(response, "usage_metadata", None),
    )


def _extract_finish_reason(response: Any) -> str:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ""
    finish_reason = getattr(candidates[0], "finish_reason", "")
    if hasattr(finish_reason, "name"):
        return str(finish_reason.name)
    return str(finish_reason or "")


def _extract_generated_text(response: Any) -> str:
    """Concatenate every generated text part from every candidate."""
    texts: list[str] = []
    for candidate in getattr(response, "candidates", None) or []:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            text = getattr(part, "text", None)
            if text:
                texts.append(text)

    if texts:
        return "".join(texts)

    text = getattr(response, "text", None)
    return text or ""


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
            "\n\nCRITICAL RETRY INSTRUCTION:\n"
            "Your previous response was invalid JSON or failed schema validation. "
            "Return ONLY one corrected JSON object. Do not include markdown, code "
            "fences, explanations, or surrounding text. The response must begin "
            "with { and end with }. "
            f"Previous validation error: {last_error}"
        )
    return f"{prompt}{retry_instruction}\n\nINPUT_JSON:\n{payload_json}"


def _parse_and_validate(raw_text: str, allowed_evidence: list[str]) -> GeminiDecisionReport:
    logger.debug("Raw Gemini response before parsing: %s", raw_text)
    json_text = _extract_json_object(raw_text)
    try:
        parsed = json.loads(json_text)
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


def _extract_json_object(raw_text: str) -> str:
    """Extract the first complete JSON object from a model response."""
    text = _strip_markdown_fence(raw_text.strip())
    if text.startswith("{") and text.endswith("}"):
        return text

    start = text.find("{")
    if start == -1:
        raise GeminiServiceError("Gemini response did not contain a JSON object")

    in_string = False
    escaped = False
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start:index + 1]

    raise GeminiServiceError("Gemini response contained an incomplete JSON object")


def _strip_markdown_fence(text: str) -> str:
    fence = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.IGNORECASE | re.DOTALL)
    match = fence.match(text)
    return match.group(1).strip() if match else text


def _load_prompt(filename: str) -> str:
    path = PROMPT_DIR / filename
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise GeminiServiceError(f"Unable to load prompt file: {path}") from exc


def _prompt_for_project(project_type: str) -> str:
    prompt_name = PROJECT_PROMPTS.get(project_type, ANALYZE_PROMPT)
    logger.debug("Using Gemini prompt %s for project_type=%s", prompt_name, project_type)
    return prompt_name


def _max_retries() -> int:
    return int(current_app.config.get("GEMINI_MAX_RETRIES", 3))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
