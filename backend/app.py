"""
app.py — Civic Planner AI
=============================================================
Application factory for the Flask backend.

Usage
-----
Development:
    flask run --port 5000

Production:
    gunicorn "app:create_app()" -b 0.0.0.0:5000

The factory pattern keeps configuration, extensions, and
blueprints isolated, making testing and deployment flexible.
=============================================================
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timezone

from flask import Flask, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import Config, config_by_name


def create_app(config_name: str | None = None) -> Flask:
    """Build and return a fully-configured Flask application."""

    # -- Resolve configuration -------------------------------------------
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development")
    cfg_class = config_by_name.get(config_name, Config)

    app = Flask(__name__)
    app.config.from_object(cfg_class)
    # Expose custom config attrs on app.config for easy access.
    for attr in dir(cfg_class):
        if attr.isupper():
            app.config.setdefault(attr, getattr(cfg_class, attr))

    # -- Logging ---------------------------------------------------------
    _configure_logging(app)
    logger = logging.getLogger(__name__)
    logger.info("Creating app  env=%s  debug=%s", config_name, app.debug)

    # -- CORS ------------------------------------------------------------
    CORS(
        app,
        origins=app.config.get("CORS_ORIGINS", ["*"]),
        supports_credentials=True,
    )

    # -- Rate Limiting ---------------------------------------------------
    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=[app.config.get("RATE_LIMIT_DEFAULT", "60/minute")],
        storage_uri="memory://",
    )
    # Apply stricter limit to the analyze endpoint.
    from routes.proposals import proposals_bp  # noqa: E402

    limiter.limit(
        app.config.get("RATE_LIMIT_ANALYZE", "10/minute")
    )(proposals_bp)

    # -- Database --------------------------------------------------------
    from dao.db import register_db  # noqa: E402

    register_db(app)

    # -- Services --------------------------------------------------------
    from services.cache_service import init_cache  # noqa: E402
    from services.geo_service import init_geo_service  # noqa: E402

    init_cache(
        ttl=app.config.get("CACHE_TTL_SECONDS", 3600),
        max_entries=app.config.get("CACHE_MAX_ENTRIES", 500),
    )
    init_geo_service(
        nominatim_url=app.config.get(
            "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
        ),
        overpass_url=app.config.get(
            "OVERPASS_BASE_URL", "https://overpass-api.de/api/interpreter"
        ),
        user_agent=app.config.get(
            "OSM_USER_AGENT", "CivicPlannerAI/1.0"
        ),
        timeout=app.config.get("OSM_TIMEOUT", 30),
        search_radius=app.config.get("OSM_SEARCH_RADIUS", 3000),
    )

    # -- Blueprints ------------------------------------------------------
    from routes.dashboard import dashboard_bp  # noqa: E402
    from routes.health import health_bp  # noqa: E402

    app.register_blueprint(health_bp)
    app.register_blueprint(proposals_bp)
    app.register_blueprint(dashboard_bp)

    # -- Global error handlers -------------------------------------------
    _register_error_handlers(app)

    logger.info("App ready — registered blueprints: %s",
                [bp.name for bp in app.blueprints.values()])
    return app


# ===================================================================
# Helpers
# ===================================================================

def _configure_logging(app: Flask) -> None:
    """Set up structured, human-readable logging to stdout."""
    level = logging.DEBUG if app.debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(level)
    # Avoid duplicate handlers on hot-reload.
    if not root.handlers:
        root.addHandler(handler)

    # Quiet noisy libraries.
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.INFO)


def _register_error_handlers(app: Flask) -> None:
    """Return consistent JSON error responses for common HTTP errors."""

    @app.errorhandler(400)
    def bad_request(exc):
        return jsonify({"error": "Bad request", "message": str(exc)}), 400

    @app.errorhandler(404)
    def not_found(exc):
        return jsonify({"error": "Not found", "message": str(exc)}), 404

    @app.errorhandler(405)
    def method_not_allowed(exc):
        return jsonify({"error": "Method not allowed", "message": str(exc)}), 405

    @app.errorhandler(422)
    def unprocessable(exc):
        return jsonify({"error": "Unprocessable entity", "message": str(exc)}), 422

    @app.errorhandler(429)
    def rate_limited(exc):
        return jsonify({
            "error": "Rate limit exceeded",
            "message": "Too many requests — please slow down.",
        }), 429

    @app.errorhandler(500)
    def server_error(exc):
        logging.getLogger(__name__).exception("Unhandled 500")
        return jsonify({
            "error": "Internal server error",
            "message": "An unexpected error occurred.",
        }), 500


# ===================================================================
# Direct-run entry point (development)
# ===================================================================

if __name__ == "__main__":
    application = create_app()
    application.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5000")),
        debug=True,
    )
