"""Integration tests — Test API endpoints with mocked services.

These tests spin up the actual FastAPI app and make HTTP requests.
External services (LLMs, DBs) are mocked.
"""

import pytest
from unittest.mock import patch, AsyncMock
from httpx import AsyncClient, ASGITransport

from src.app import create_app


@pytest.fixture
def app():
    """Create test app instance."""
    with patch("src.app.init_databases", new_callable=AsyncMock):
        with patch("src.app.close_databases", new_callable=AsyncMock):
            test_app = create_app()
            yield test_app


@pytest.fixture
async def client(app):
    """Async HTTP client for testing."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestHealthEndpoint:
    """Test /health endpoint."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "uptime_seconds" in data


class TestAuthMiddleware:
    """Test API key authentication."""

    @pytest.mark.asyncio
    async def test_missing_api_key_returns_401(self, client):
        response = await client.post(
            "/api/query",
            json={"question": "What is RAG?"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_api_key_returns_401(self, client):
        response = await client.post(
            "/api/query",
            json={"question": "What is RAG?"},
            headers={"X-API-Key": "wrong-key"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_valid_api_key_passes_auth(self, client):
        """With valid key, should pass auth (may fail at service layer — that's OK)."""
        response = await client.post(
            "/api/query",
            json={"question": "What is RAG?"},
            headers={"X-API-Key": "dev-api-key-change-in-production"},
        )
        # Should NOT be 401 (auth passed)
        assert response.status_code != 401
