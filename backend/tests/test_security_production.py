import json
import logging

from fastapi.testclient import TestClient

from app.main import _JsonLogFormatter


def test_correlation_id_csrf_origin_guard_and_json_logging(client: TestClient):
    # 1. X-Request-ID generation and propagation
    r1 = client.get("/health")
    assert r1.status_code == 200
    assert r1.headers.get("x-request-id")
    assert r1.headers.get("permissions-policy") == "camera=(), microphone=(), geolocation=()"

    r2 = client.get("/health", headers={"X-Request-ID": "trace-abc-123"})
    assert r2.status_code == 200
    assert r2.headers.get("x-request-id") == "trace-abc-123"

    # 2. CSRF origin guard on cookie-authenticated mutations without Bearer header
    client.post(
        "/api/auth/register",
        json={
            "fullName": "CSRF User",
            "workEmail": "csrf@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "CSRF WS",
            "role": "Freelancer",
            "terms": True,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "csrf@example.com", "password": "Password123!", "remember": False},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # Forged cross-site Origin using cookie auth (no Authorization header) must be blocked (403)
    blocked = client.post(
        "/api/projects",
        json={"project_name": "Evil CSRF Project", "project_description": ""},
        headers={"Origin": "https://evil.attacker.example"},
    )
    assert blocked.status_code == 403
    assert "origin" in blocked.json()["detail"].lower()

    # Valid allowed Origin using cookie auth succeeds (201)
    allowed_cookie = client.post(
        "/api/projects",
        json={"project_name": "Legit Cookie Project", "project_description": ""},
        headers={"Origin": "http://localhost:3000"},
    )
    assert allowed_cookie.status_code == 201

    # Explicit Bearer-authenticated API call also succeeds cleanly
    bearer_call = client.post(
        "/api/projects",
        json={"project_name": "Bearer Project", "project_description": ""},
        headers={"Authorization": f"Bearer {token}", "Origin": "http://localhost:3000"},
    )
    assert bearer_call.status_code == 201

    # 3. Structured JSON log formatter output
    formatter = _JsonLogFormatter()
    record = logging.LogRecord(
        name="briefready.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Structured audit entry",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-xyz"
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["request_id"] == "req-xyz"
    assert parsed["message"] == "Structured audit entry"


def test_redis_rate_limiter_enforcement_and_fail_open(client: TestClient, monkeypatch):
    import sys
    import types
    from app.core.config import get_settings
    from app.core.dependencies import _REDIS_CLIENTS, reset_rate_limits

    reset_rate_limits()
    _REDIS_CLIENTS.clear()

    state = {"count": 0, "fail": False}

    class FakePipeline:
        def incr(self, _k, _amt):
            state["count"] += 1

        def expire(self, _k, _ttl):
            return None

        def execute(self):
            if state["fail"]:
                raise ConnectionError("redis://secret-pass@redis-host:6379 down")
            return [state["count"], True]

    class FakeRedisClient:
        def pipeline(self):
            return FakePipeline()

    fake_redis_mod = types.SimpleNamespace(
        Redis=types.SimpleNamespace(from_url=lambda *_args, **_kwargs: FakeRedisClient())
    )
    monkeypatch.setitem(sys.modules, "redis", fake_redis_mod)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("REDIS_URL", "redis://:secret-redis-password@localhost:6379/0")
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()

    try:
        for _ in range(2):
            r = client.post(
                "/api/auth/login",
                json={"email": "nobody@example.com", "password": "Password123!", "remember": False},
            )
            assert r.status_code == 401
        blocked = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "Password123!", "remember": False},
        )
        assert blocked.status_code == 429
        assert blocked.headers.get("retry-after") is not None

        # Simulate Redis failure -> safely fails open to in-memory limiter without leaking REDIS_URL
        state["fail"] = True
        fallback_attempt = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "Password123!", "remember": False},
        )
        assert fallback_attempt.status_code == 401
        assert "secret-redis-password" not in fallback_attempt.text
    finally:
        reset_rate_limits()
        _REDIS_CLIENTS.clear()
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("REDIS_URL", "")
        get_settings.cache_clear()


def test_vercel_health_routes_upload_path_and_origin_allowlist(client: TestClient, monkeypatch):
    from pathlib import Path
    from app.core.config import Settings, get_settings

    api_health = client.get("/api/health")
    assert api_health.status_code == 200
    assert api_health.json()["status"] == "ok"

    api_ready = client.get("/api/health/ready")
    assert api_ready.status_code == 200
    assert api_ready.json()["database"] == "ok"

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "briefready-preview.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "briefready.vercel.app")
    get_settings.cache_clear()
    try:
        cfg = Settings(ENVIRONMENT="production", DEBUG=False, SECRET_KEY="a" * 48, MONGODB_URL="mongodb+srv://u:p@cluster.mongodb.net/")
        assert cfg.upload_path == Path("/tmp/briefready-uploads")
        assert "https://briefready-preview.vercel.app" in cfg.cors_origin_list
        assert "https://briefready.vercel.app" in cfg.cors_origin_list
    finally:
        get_settings.cache_clear()
