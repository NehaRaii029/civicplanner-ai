"""
services/osm_client.py — Civic Planner AI
=============================================================
Low-level HTTP client for the two OpenStreetMap APIs:

  1. **Nominatim** — reverse geocoding (lat/lng → address).
  2. **Overpass**  — nearby-facility queries (POI search by
     amenity/highway/leisure tags within a configurable radius).

Design principles
-----------------
* **Retry with back-off**: transient 5xx / timeout errors are
  retried up to 3 times with exponential back-off.
* **Timeout enforcement**: every request uses the configured
  ``OSM_TIMEOUT`` (default 30 s).
* **Rate-limit courtesy**: Nominatim policy asks for ≤ 1 req/s;
  the client sleeps 1.1 s between Nominatim calls.
* **Graceful fallback**: on persistent failure, methods return
  sensible empty defaults so the caller never crashes.
=============================================================
"""

from __future__ import annotations

import logging
import time
from math import atan2, cos, radians, sin, sqrt
from typing import Any, Optional

import requests
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_BACKOFF_BASE = 1.5  # seconds
_NOMINATIM_COURTESY_DELAY = 1.1  # seconds between Nominatim calls


class OSMClient:
    """Thin wrapper around Nominatim + Overpass HTTP endpoints."""

    def __init__(
        self,
        nominatim_url: str = "https://nominatim.openstreetmap.org",
        overpass_url: str = "https://overpass-api.de/api/interpreter",
        user_agent: str = "CivicPlannerAI/1.0",
        timeout: int = 30,
        search_radius: int = 3000,
    ) -> None:
        self._nominatim = nominatim_url.rstrip("/")
        self._overpass = overpass_url.rstrip("/")
        self._timeout = timeout
        self._radius = search_radius
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": user_agent})
        self._last_nominatim_call: float = 0.0

    # =================================================================
    # Nominatim — reverse geocode
    # =================================================================

    def reverse_geocode(
        self, lat: float, lng: float
    ) -> dict[str, Any]:
        """Convert (lat, lng) → address dict via Nominatim.

        Returns a dict with at least ``display_name`` and ``address``
        keys.  On failure, returns a minimal fallback.
        """
        self._nominatim_throttle()

        url = f"{self._nominatim}/reverse"
        params = {
            "lat": lat,
            "lon": lng,
            "format": "jsonv2",
            "addressdetails": 1,
            "zoom": 18,
        }

        data = self._get_with_retry(url, params=params)
        if data is None:
            logger.warning(
                "Nominatim reverse-geocode failed for (%s, %s) — using fallback",
                lat, lng,
            )
            return {
                "display_name": f"Location ({lat:.4f}, {lng:.4f})",
                "address": {},
            }
        return data

    # =================================================================
    # Overpass — nearby facilities
    # =================================================================

    # Overpass QL tag filters grouped by our internal facility type.
    _OVERPASS_TAGS: dict[str, list[str]] = {
        "school": ['["amenity"="school"]'],
        "college": ['["amenity"="college"]', '["amenity"="university"]'],
        "hospital": ['["amenity"="hospital"]'],
        "clinic": ['["amenity"="clinic"]', '["amenity"="doctors"]'],
        "park": ['["leisure"="park"]', '["leisure"="garden"]'],
        "bus_stop": [
            '["highway"="bus_stop"]',
            '["public_transport"="stop_position"]["bus"="yes"]',
            '["amenity"="bus_station"]',
        ],
        "metro_station": [
            '["railway"="station"]',
            '["station"="subway"]',
            '["railway"="subway_entrance"]',
        ],
        "government_building": [
            '["amenity"="townhall"]',
            '["office"="government"]',
            '["amenity"="courthouse"]',
        ],
        "major_road": [
            '["highway"="primary"]',
            '["highway"="secondary"]',
            '["highway"="trunk"]',
        ],
    }

    # Extra tags to look for when searching facilities similar to the
    # proposed project type (maps ProjectType → Overpass filters).
    _SIMILAR_TAGS: dict[str, list[str]] = {
        "bus_stop": [
            '["highway"="bus_stop"]',
            '["amenity"="bus_station"]',
        ],
        "community_library": [
            '["amenity"="library"]',
        ],
        "park": [
            '["leisure"="park"]',
            '["leisure"="playground"]',
        ],
        "ev_charging": [
            '["amenity"="charging_station"]',
        ],
        "healthcare_center": [
            '["amenity"="hospital"]',
            '["amenity"="clinic"]',
            '["amenity"="doctors"]',
        ],
        "metro_station": [
            '["railway"="station"]',
            '["station"="subway"]',
        ],
    }

    def query_nearby(
        self,
        lat: float,
        lng: float,
        project_type: Optional[str] = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Run a single consolidated Overpass query and return results
        bucketed by facility type.

        Returns
        -------
        dict mapping facility-type strings to lists of
        ``{"name": ..., "lat": ..., "lng": ..., "distance_m": ...}``
        dicts, already sorted by distance ascending.
        """
        query = self._build_overpass_query(lat, lng, project_type)
        raw = self._post_with_retry(
            self._overpass, data={"data": query}
        )
        if raw is None:
            logger.warning(
                "Overpass query failed for (%s, %s) — returning empty context",
                lat, lng,
            )
            return {}

        elements: list[dict] = raw.get("elements", [])
        return self._bucket_elements(elements, lat, lng, project_type)

    # -----------------------------------------------------------------
    # Overpass query builder
    # -----------------------------------------------------------------

    def _build_overpass_query(
        self, lat: float, lng: float, project_type: Optional[str]
    ) -> str:
        """Construct a single Overpass QL query covering all categories."""
        r = self._radius
        unions: list[str] = []

        for _ftype, tag_filters in self._OVERPASS_TAGS.items():
            for tf in tag_filters:
                unions.append(f"  node{tf}(around:{r},{lat},{lng});")
                unions.append(f"  way{tf}(around:{r},{lat},{lng});")

        # Similar-facility search.
        if project_type and project_type in self._SIMILAR_TAGS:
            for tf in self._SIMILAR_TAGS[project_type]:
                unions.append(f"  node{tf}(around:{r},{lat},{lng});")
                unions.append(f"  way{tf}(around:{r},{lat},{lng});")

        body = "\n".join(unions)
        return f"[out:json][timeout:{self._timeout}];\n(\n{body}\n);\nout center body qt;"

    # -----------------------------------------------------------------
    # Result bucketing
    # -----------------------------------------------------------------

    def _bucket_elements(
        self,
        elements: list[dict],
        origin_lat: float,
        origin_lng: float,
        project_type: Optional[str],
    ) -> dict[str, list[dict[str, Any]]]:
        """Classify Overpass elements into our facility categories."""
        buckets: dict[str, list[dict]] = {
            "schools": [],
            "colleges": [],
            "hospitals": [],
            "clinics": [],
            "parks": [],
            "bus_stops": [],
            "metro_stations": [],
            "government_buildings": [],
            "roads": [],
            "similar_facilities": [],
        }

        similar_tag_values: set[str] = set()
        if project_type and project_type in self._SIMILAR_TAGS:
            for tf in self._SIMILAR_TAGS[project_type]:
                # Extract the value from '["key"="value"]'.
                parts = tf.strip("[]").replace('"', "").split("=")
                if len(parts) == 2:
                    similar_tag_values.add(parts[1])

        for el in elements:
            tags = el.get("tags", {})
            name = (
                tags.get("name")
                or tags.get("name:en")
                or tags.get("official_name")
                or tags.get("operator")
                or "Unnamed"
            )
            # Coordinates: nodes have lat/lon directly; ways have center.
            el_lat = el.get("lat") or (el.get("center", {}).get("lat"))
            el_lng = el.get("lon") or (el.get("center", {}).get("lon"))
            if el_lat is None or el_lng is None:
                continue

            dist = self._haversine(origin_lat, origin_lng, el_lat, el_lng)
            entry = {
                "name": name,
                "lat": el_lat,
                "lng": el_lng,
                "distance_m": round(dist),
            }

            # Classify into the first matching bucket.
            categorized = False
            amenity = tags.get("amenity", "")
            leisure = tags.get("leisure", "")
            highway = tags.get("highway", "")
            railway = tags.get("railway", "")
            office = tags.get("office", "")
            station = tags.get("station", "")
            pt = tags.get("public_transport", "")

            if amenity == "school":
                buckets["schools"].append(entry)
                categorized = True
            elif amenity in ("college", "university"):
                buckets["colleges"].append(entry)
                categorized = True
            elif amenity == "hospital":
                buckets["hospitals"].append(entry)
                categorized = True
            elif amenity in ("clinic", "doctors"):
                buckets["clinics"].append(entry)
                categorized = True
            elif leisure in ("park", "garden"):
                buckets["parks"].append(entry)
                categorized = True
            elif (
                highway == "bus_stop"
                or amenity == "bus_station"
                or (pt == "stop_position" and tags.get("bus") == "yes")
            ):
                buckets["bus_stops"].append(entry)
                categorized = True
            elif (
                railway in ("station", "subway_entrance")
                or station == "subway"
            ):
                buckets["metro_stations"].append(entry)
                categorized = True
            elif (
                amenity in ("townhall", "courthouse")
                or office == "government"
            ):
                buckets["government_buildings"].append(entry)
                categorized = True
            elif highway in ("primary", "secondary", "trunk"):
                buckets["roads"].append(entry)
                categorized = True

            # Check for similar-facility match (may overlap).
            if project_type and similar_tag_values:
                for val in similar_tag_values:
                    if val in (amenity, leisure, highway, railway, station):
                        # Avoid exact duplication if already categorized
                        # into the same bucket.
                        if not categorized or val not in (amenity, leisure):
                            buckets["similar_facilities"].append(entry)
                        break

        # Sort each bucket by distance.
        for key in buckets:
            buckets[key].sort(key=lambda x: x["distance_m"])

        return buckets

    # -----------------------------------------------------------------
    # HTTP helpers with retry
    # -----------------------------------------------------------------

    def _get_with_retry(
        self, url: str, **kwargs: Any
    ) -> Optional[dict]:
        kwargs.setdefault("timeout", self._timeout)
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                resp = self._session.get(url, **kwargs)
                resp.raise_for_status()
                return resp.json()
            except RequestException as exc:
                logger.warning(
                    "GET %s attempt %d/%d failed: %s",
                    url, attempt, _MAX_RETRIES, exc,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(_BACKOFF_BASE ** attempt)
        return None

    def _post_with_retry(
        self, url: str, **kwargs: Any
    ) -> Optional[dict]:
        kwargs.setdefault("timeout", self._timeout)
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                resp = self._session.post(url, **kwargs)
                resp.raise_for_status()
                return resp.json()
            except RequestException as exc:
                logger.warning(
                    "POST %s attempt %d/%d failed: %s",
                    url, attempt, _MAX_RETRIES, exc,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(_BACKOFF_BASE ** attempt)
        return None

    # -----------------------------------------------------------------
    # Nominatim rate-limit courtesy
    # -----------------------------------------------------------------

    def _nominatim_throttle(self) -> None:
        """Ensure at least 1.1 s between Nominatim requests."""
        now = time.monotonic()
        elapsed = now - self._last_nominatim_call
        if elapsed < _NOMINATIM_COURTESY_DELAY:
            time.sleep(_NOMINATIM_COURTESY_DELAY - elapsed)
        self._last_nominatim_call = time.monotonic()

    # -----------------------------------------------------------------
    # Haversine distance
    # -----------------------------------------------------------------

    @staticmethod
    def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Return the great-circle distance in metres."""
        R = 6_371_000  # Earth radius in metres
        phi1, phi2 = radians(lat1), radians(lat2)
        dphi = radians(lat2 - lat1)
        dlam = radians(lng2 - lng1)
        a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlam / 2) ** 2
        return R * 2 * atan2(sqrt(a), sqrt(1 - a))
