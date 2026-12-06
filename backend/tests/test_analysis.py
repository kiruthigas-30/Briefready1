import json
from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.config import get_settings
from app.services import ai_service


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _create_project(client: TestClient, auth_headers: dict[str, str], name: str = "Online Shop") -> int:
    res = client.post(
        "/api/projects",
        json={"project_name": name, "project_description": "E-commerce MVP"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_analysis_ambiguity_conflict_clarification_and_brief(
    client: TestClient, auth_headers: dict[str, str]
):
    project_id = _create_project(client, auth_headers)

    conversation_text = (
        "We need an online shopping application. "
        "Users must register before purchasing. "
        "Users must be able to purchase products without creating an account. "
        "Admins should manage products. "
        "Payment should be secure. "
        "The application should load quickly and launch ASAP."
    )

    analysis_res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": conversation_text},
        headers=auth_headers,
    )
    assert analysis_res.status_code == 200
    data = analysis_res.json()

    assert data["provider"] == "deterministic_fallback"
    assert data["is_fallback"] is True
    assert data["fallback_reason"] == "GEMINI_API_KEY is not configured."
    assert len(data["requirements"]) >= 4
    assert len(data["ambiguities"]) >= 2
    assert len(data["conflicts"]) >= 1
    assert len(data["clarification_questions"]) >= 1

    # Check history endpoint
    history = client.get(f"/api/analysis/{project_id}/history", headers=auth_headers)
    assert history.status_code == 200
    assert len(history.json()) == 1

    # Answer first clarification question
    q_id = data["clarification_questions"][0]["id"]
    answer_res = client.put(
        f"/api/clarifications/{q_id}/answer",
        json={"answer": "Page load must be under 1.5 seconds.", "confirm_requirement": True},
        headers=auth_headers,
    )
    assert answer_res.status_code == 200
    assert answer_res.json()["status"] == "confirmed"

    # Generate project brief and export PDF
    brief_res = client.post(f"/api/projects/{project_id}/brief/generate", headers=auth_headers)
    assert brief_res.status_code == 200
    brief = brief_res.json()
    assert "Online Shop" in brief["executive_summary"]

    pdf_res = client.get(f"/api/projects/{project_id}/brief/export", headers=auth_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"


def test_gemini_ai_extraction_persists_structured_results(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key-secret")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    get_settings.cache_clear()

    llm_payload = {
        "project_summary": "Clothing e-commerce platform with customer checkout and admin tools.",
        "requirements": {
            "functional": [
                {
                    "requirement_title": "Customer account registration",
                    "requirement_description": "Customers can register and sign in to manage orders.",
                    "requirement_type": "functional",
                    "category": "Functional",
                    "priority": "high",
                    "confidence_score": 0.92,
                    "status": "confirmed",
                    "source_reference": "Customers should register",
                }
            ],
            "non_functional": [
                {
                    "requirement_title": "Fast page loading",
                    "requirement_description": "Application must load quickly without defined SLA.",
                    "requirement_type": "non_functional",
                    "category": "Non-functional",
                    "priority": "high",
                    "confidence_score": 0.55,
                    "status": "unclear",
                    "source_reference": "load quickly",
                }
            ],
            "business": [],
        },
        "ambiguities": [
            {
                "ambiguous_statement": "load quickly",
                "explanation": "No target page-load latency is specified.",
                "suggested_clarification": "What is the target maximum page load time in seconds?",
                "severity": "high",
            }
        ],
        "missing_requirements": [
            {
                "requirement_title": "Payment gateway selection",
                "requirement_description": "No payment provider is named for online checkout.",
                "requirement_type": "functional",
                "category": "Integration",
                "priority": "high",
                "confidence_score": 0.4,
                "status": "missing",
                "source_reference": None,
                "question": "Which payment gateway should be integrated?",
                "reason": "Gateway choice defines API scope and supported payment methods.",
            }
        ],
        "conflicts": [],
        "clarification_questions": [
            {
                "question": "What is the target maximum page load time in seconds?",
                "reason": "Needed for performance benchmarking.",
                "related_requirement_title": "Fast page loading",
            },
            {
                "question": "Which payment gateway should be integrated?",
                "reason": "Needed for checkout integration.",
                "related_requirement_title": "Payment gateway selection",
            },
        ],
        "assumptions": ["Responsive web application targeted first."],
        "recommendations": ["Define refund policy before launch."],
    }

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            # Include markdown code fences to verify parser resilience
            fenced = f"```json\n{json.dumps(llm_payload)}\n```"
            return {"candidates": [{"content": {"parts": [{"text": fenced}]}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            assert "generativelanguage.googleapis.com" in url
            assert headers is not None
            assert headers.get("x-goog-api-key") == "test-gemini-key-secret"
            return FakeResponse()

    monkeypatch.setattr(ai_service.httpx, "Client", FakeClient)

    project_id = _create_project(client, auth_headers, "Gemini Store")
    res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Customers should register and pay online. The site must load quickly."},
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()

    assert body["provider"] == "gemini:gemini-3.5-flash-lite"
    assert body["is_fallback"] is False
    assert body["fallback_reason"] is None
    assert body["counts"]["confirmed"] == 1
    assert body["counts"]["unclear"] == 1
    assert body["counts"]["missing"] == 1
    assert len(body["clarification_questions"]) == 2

    # Confirm persisted in SQLite on subsequent GET
    fetched = client.get(f"/api/analysis/{project_id}", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.json()["provider"] == "gemini:gemini-3.5-flash-lite"
    assert fetched.json()["is_fallback"] is False
    assert len(fetched.json()["requirements"]) == 3


def test_openai_ai_extraction_succeeds(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    get_settings.cache_clear()

    llm_payload = {
        "project_summary": "Client portal with invoice downloads.",
        "requirements": {
            "functional": [
                {
                    "requirement_title": "Invoice download",
                    "requirement_description": "Clients download monthly PDF invoices.",
                    "requirement_type": "functional",
                    "category": "Functional",
                    "priority": "high",
                    "confidence_score": 0.9,
                    "status": "confirmed",
                    "source_reference": "download monthly invoices",
                }
            ],
            "non_functional": [],
            "business": [],
        },
        "ambiguities": [],
        "missing_requirements": [],
        "conflicts": [],
        "clarification_questions": [],
        "assumptions": [],
        "recommendations": [],
    }

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(llm_payload)}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            assert url.endswith("/chat/completions")
            assert headers["Authorization"] == "Bearer test-openai-key"
            return FakeResponse()

    monkeypatch.setattr(ai_service.httpx, "Client", FakeClient)

    project_id = _create_project(client, auth_headers, "OpenAI Portal")
    res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Clients need to sign in and download monthly invoices."},
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["provider"] == "openai:gpt-4o-mini"
    assert body["is_fallback"] is False
    assert body["requirements"][0]["requirement_title"] == "Invoice download"


def test_invalid_ai_json_response_uses_transparent_fallback_and_respects_strict_mode(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "true")
    get_settings.cache_clear()

    class InvalidJsonResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "not valid json {"}]}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return InvalidJsonResponse()

    monkeypatch.setattr(ai_service.httpx, "Client", FakeClient)

    project_id = _create_project(client, auth_headers, "Invalid JSON Project")
    res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Users should log in and view dashboards quickly."},
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["provider"] == "deterministic_fallback"
    assert body["is_fallback"] is True
    assert "invalid structured JSON" in (body["fallback_reason"] or "")

    # When fallback is disabled, invalid response returns 503 and preserves existing DB rows
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "false")
    get_settings.cache_clear()
    strict_res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Users should log in and view dashboards quickly."},
        headers=auth_headers,
    )
    assert strict_res.status_code == 503
    assert "test-gemini-key" not in strict_res.text
    existing = client.get(f"/api/projects/{project_id}/requirements", headers=auth_headers)
    assert len(existing.json()) >= 1


def test_provider_timeout_handles_error_without_exposing_secrets(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-should-never-leak")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "false")
    get_settings.cache_clear()

    class TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("Timed out connecting to Gemini")

    monkeypatch.setattr(ai_service.httpx, "Client", TimeoutClient)

    project_id = _create_project(client, auth_headers, "Timeout Project")
    res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Customers should be able to place orders and track deliveries."},
        headers=auth_headers,
    )
    assert res.status_code == 503
    assert "timed out" in res.json()["error"].lower()
    assert "secret-key-should-never-leak" not in res.text


def test_empty_conversation_and_rate_limit_429_handling(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    project_id = _create_project(client, auth_headers, "Edge Analysis Project")
    empty_res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": ""},
        headers=auth_headers,
    )
    assert empty_res.status_code == 422

    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "rate-limit-key")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "true")
    get_settings.cache_clear()

    class RateLimitResponse:
        status_code = 429

        def raise_for_status(self):
            raise httpx.HTTPStatusError("429 Too Many Requests", request=None, response=self)

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return RateLimitResponse()

    monkeypatch.setattr(ai_service.httpx, "Client", FakeClient)
    rl_res = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Customers should browse products and pay online."},
        headers=auth_headers,
    )
    assert rl_res.status_code == 200
    body = rl_res.json()
    assert body["is_fallback"] is True
    assert "429" in (body["fallback_reason"] or "")
