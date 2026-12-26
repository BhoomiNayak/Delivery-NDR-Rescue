"""OpenAPI schema URL tests.

Verifies that:
- The schema is served at /api/openapi.json (proxied by the /api/* Vercel rewrite).
- The document contains a valid `openapi` version field, so Swagger UI can render it.
- The legacy default path /openapi.json is NOT served (would 404 through the Vercel
  SPA fallback, breaking the UI — keep it absent at the FastAPI level too).
"""
import pytest


@pytest.mark.asyncio
async def test_openapi_served_at_api_path(app_client):
    resp = await app_client.get("/api/openapi.json")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    body = resp.json()
    assert "openapi" in body, "Schema missing 'openapi' version field"
    # Must start with "3." to be a valid OpenAPI 3.x document
    assert body["openapi"].startswith("3."), (
        f"Unexpected openapi version: {body['openapi']}"
    )


@pytest.mark.asyncio
async def test_legacy_openapi_path_not_json_schema(app_client):
    """The root /openapi.json must NOT serve the OpenAPI schema.

    When frontend/dist exists, FastAPI's SPA catch-all returns the React
    index page there (HTTP 200 HTML).  When it doesn't, FastAPI returns 404.
    Either way, the response must not be a JSON document with an 'openapi'
    version field — that would mean Swagger is fetching the schema from the
    wrong path and Vercel would have proxied it incorrectly.
    """
    resp = await app_client.get("/openapi.json")
    # Accept 404 (no dist) or 200 HTML (SPA catch-all) — but never the schema.
    if resp.status_code == 200:
        content_type = resp.headers.get("content-type", "")
        assert "application/json" not in content_type, (
            "Got JSON at /openapi.json — openapi_url must be /api/openapi.json, not /openapi.json."
        )
    else:
        assert resp.status_code == 404, (
            f"Unexpected status {resp.status_code} at /openapi.json"
        )


@pytest.mark.asyncio
async def test_swagger_ui_accessible(app_client):
    """Docs page must still load after the openapi_url change."""
    resp = await app_client.get("/api/docs")
    assert resp.status_code == 200
    assert b"swagger" in resp.content.lower() or b"openapi" in resp.content.lower()
