from httpx import ASGITransport, AsyncClient

from app.main import app


async def test_health_returns_ok():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_returns_structured_checks():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/ready")

    body = response.json()
    assert "status" in body
    assert "checks" in body
    assert set(body["checks"].keys()) == {
        "postgres",
        "redis",
        "blob_storage",
        "azure_search",
        "azure_openai",
        "content_safety",
    }
    for check in body["checks"].values():
        assert "ok" in check
        assert "detail" in check
