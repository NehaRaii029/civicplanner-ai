"""
services/geo_service.py — Civic Planner AI
=============================================================
High-level geographic context service.

Orchestrates the OSM client + cache to produce a clean
``GeoContext`` object from raw coordinates.  This is the
single entry-point that route handlers call — it handles:

  1. Cache lookup (keyed on rounded lat/lng + project type).
  2. Nominatim reverse-geocode → human-readable address.
  3. Overpass nearby-facility query.
  4. Normalization into a ``GeoContext`` Pydantic model.
  5. Cache storage of the result.
  6. Graceful fallback on any failure.
=============================================================
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from models.schemas import GeoContext, NearbyFacility
from services.cache_service import get_cache
from services.osm_client import OSMClient

logger = logging.getLogger(__name__)

# Module-level client — initialized by the app factory.
_client: Optional[OSMClient] = None


def init_geo_service(
    nominatim_url: str,
    overpass_url: str,
    user_agent: str,
    timeout: int,
    search_radius: int,
) -> None:
    """Create the module-level OSMClient with app settings."""
    global _client  # noqa: PLW0603
    _client = OSMClient(
        nominatim_url=nominatim_url,
        overpass_url=overpass_url,
        user_agent=user_agent,
        timeout=timeout,
        search_radius=search_radius,
    )
    logger.info(
        "GeoService initialized  nominatim=%s  overpass=%s  radius=%dm",
        nominatim_url, overpass_url, search_radius,
    )


def get_client() -> OSMClient:
    """Return the module-level OSMClient (error if not initialized)."""
    if _client is None:
        raise RuntimeError("GeoService not initialized — call init_geo_service first")
    return _client


# -----------------------------------------------------------------
# Public API
# -----------------------------------------------------------------

def build_geo_context(
    lat: float,
    lng: float,
    project_type: Optional[str] = None,
) -> GeoContext:
    """Return a fully-populated GeoContext for the given coordinates.

    Results are cached by (rounded lat/lng, project_type) so that
    repeated analyses at the same spot skip the network round-trips.
    """
    cache = get_cache()
    cache_key = _make_key(lat, lng, project_type)
    cached = cache.get(cache_key)
    if cached is not None:
        logger.info("GeoContext cache HIT for (%s, %s)", lat, lng)
        return cached

    client = get_client()

    # --- Step 1: reverse geocode ---
    address_str = _reverse_geocode(client, lat, lng)

    # --- Step 2: nearby facilities ---
    buckets = _query_nearby(client, lat, lng, project_type)

    # --- Step 3: normalize into GeoContext ---
    geo = _normalize(address_str, buckets)

    cache.set(cache_key, geo)
    logger.info("GeoContext built and cached for (%s, %s)", lat, lng)
    return geo


def flatten_nearby(geo: GeoContext) -> list[dict[str, Any]]:
    """Flatten a GeoContext into the ``nearby_facilities`` list format
    expected by the frontend (type + name + distance_m)."""
    facilities: list[dict[str, Any]] = []
    type_map = {
        "schools": "school",
        "colleges": "college",
        "hospitals": "hospital",
        "clinics": "clinic",
        "parks": "park",
        "bus_stops": "bus_stop",
        "metro_stations": "metro_station",
        "government_buildings": "government_building",
        "roads": "major_road",
        "similar_facilities": "similar_facility",
    }
    for field, ftype in type_map.items():
        for f in getattr(geo, field, []):
            facilities.append({
                "type": ftype,
                "name": f.name,
                "distance_m": f.distance_m,
            })
    facilities.sort(key=lambda x: x["distance_m"])
    return facilities


# -----------------------------------------------------------------
# Internal helpers
# -----------------------------------------------------------------

def _make_key(lat: float, lng: float, project_type: Optional[str]) -> str:
    """Create a deterministic cache key (rounded to ~100 m)."""
    return f"geo:{round(lat, 3)}:{round(lng, 3)}:{project_type or 'none'}"


def _reverse_geocode(client: OSMClient, lat: float, lng: float) -> str:
    """Reverse-geocode and return a human-readable address string."""
    try:
        data = client.reverse_geocode(lat, lng)
        return data.get("display_name", f"Location ({lat:.4f}, {lng:.4f})")
    except Exception:
        logger.exception("Reverse geocode failed for (%s, %s)", lat, lng)
        return f"Location ({lat:.4f}, {lng:.4f})"


def _query_nearby(
    client: OSMClient,
    lat: float,
    lng: float,
    project_type: Optional[str],
) -> dict[str, list[dict[str, Any]]]:
    """Query Overpass and return raw buckets, falling back to empty."""
    try:
        return client.query_nearby(lat, lng, project_type)
    except Exception:
        logger.exception("Overpass query failed for (%s, %s)", lat, lng)
        return {}


def _normalize(
    address: str,
    buckets: dict[str, list[dict[str, Any]]],
) -> GeoContext:
    """Map raw bucket dicts into a validated GeoContext model."""

    def _to_facilities(items: list[dict], facility_type: str) -> list[NearbyFacility]:
        return [
            NearbyFacility(
                type=facility_type,
                name=item["name"],
                distance_m=item["distance_m"],
            )
            for item in items
        ]

    return GeoContext(
        address=address,
        schools=_to_facilities(buckets.get("schools", []), "school"),
        colleges=_to_facilities(buckets.get("colleges", []), "college"),
        hospitals=_to_facilities(buckets.get("hospitals", []), "hospital"),
        clinics=_to_facilities(buckets.get("clinics", []), "clinic"),
        parks=_to_facilities(buckets.get("parks", []), "park"),
        busStops=_to_facilities(buckets.get("bus_stops", []), "bus_stop"),
        metroStations=_to_facilities(buckets.get("metro_stations", []), "metro_station"),
        governmentBuildings=_to_facilities(buckets.get("government_buildings", []), "government_building"),
        roads=_to_facilities(buckets.get("roads", []), "major_road"),
        similarFacilities=_to_facilities(buckets.get("similar_facilities", []), "similar_facility"),
    )
