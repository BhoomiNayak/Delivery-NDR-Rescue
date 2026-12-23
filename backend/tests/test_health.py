"""Health endpoint smoke test."""
import pytest
import httpx


@pytest.mark.asyncio
async def test_health():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8001") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
