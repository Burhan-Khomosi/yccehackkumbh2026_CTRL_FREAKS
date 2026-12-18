from sqlalchemy import create_engine


def test_health_ok_when_database_up(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"
    assert "version" in body


def test_health_reports_unhealthy_when_database_down(client, monkeypatch):
    # Point the app at a port nothing listens on and confirm /health does NOT claim to be healthy.
    dead = create_engine(
        "postgresql+psycopg://nobody:nopass@127.0.0.1:1/none", connect_args={"connect_timeout": 1}
    )
    monkeypatch.setattr("app.db.get_engine", lambda: dead)
    r = client.get("/health")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "unhealthy"
    assert body["database"] == "down"


def test_request_id_header_is_returned_and_echoed(client):
    assert client.get("/health").headers["X-Request-ID"]
    r = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"


def test_unknown_route_returns_structured_404(client):
    r = client.get("/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["detail"] == "Not Found"
    assert body["request_id"]
