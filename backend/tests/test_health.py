from fastapi.testclient import TestClient

from app.main import create_app


def client() -> TestClient:
    return TestClient(create_app())


def test_health_ok() -> None:
    c = client()
    for path in ("/health", "/api/v1/health"):
        res = c.get(path)
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["version"] == "0.1.0"


def test_request_id_generated() -> None:
    res = client().get("/api/v1/health")
    rid = res.headers.get("X-Request-ID")
    assert rid and len(rid) == 32


def test_request_id_echoed_when_safe() -> None:
    res = client().get("/api/v1/health", headers={"X-Request-ID": "abc-123"})
    assert res.headers["X-Request-ID"] == "abc-123"


def test_request_id_replaced_when_unsafe() -> None:
    res = client().get("/api/v1/health", headers={"X-Request-ID": "bad id\n<script>"})
    assert res.headers["X-Request-ID"] != "bad id\n<script>"


def test_cors_allows_configured_origin() -> None:
    res = client().options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_unknown_route_404() -> None:
    assert client().get("/api/v1/nope").status_code == 404
