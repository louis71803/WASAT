"""Tests for GET /api/v1/health endpoint and core configuration."""

from pathlib import Path

from app.core.config import get_settings
from app.main import app
from fastapi.testclient import TestClient


def test_health_check_returns_200() -> None:
    """Verify GET /api/v1/health responds with HTTP 200 and expected schema including env and firefly_target."""
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "W.A.S.A.T."
    assert "version" in payload
    assert payload["env"] in ("development", "production")
    assert payload["environment"] in ("development", "production")
    assert "firefly_target" in payload
    assert isinstance(payload["firefly_configured"], bool)
    assert payload["connected_terminals"] == 0


def test_settings_uses_pathlib() -> None:
    """Ensure database path resolution strictly uses pathlib.Path."""
    settings = get_settings()
    assert isinstance(settings.wasat_db_path, Path)
    assert isinstance(settings.resolved_db_path, Path)
    assert settings.resolved_db_path.is_absolute()
