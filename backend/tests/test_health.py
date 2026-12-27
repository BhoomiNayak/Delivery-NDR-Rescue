"""Health endpoint smoke test using the in-process FastAPI app."""
import pytest


@pytest.mark.asyncio
async def test_health(app_client):
    resp = await app_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
