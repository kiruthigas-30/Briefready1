import json
from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.services import ai_service


def test_ambiguity_conflict_conversation_crud_and_brief_versioning(
    client: TestClient, auth_headers: dict[str, str]
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Versioned App", "project_description": "Initial scope"},
        headers=auth_headers,
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    # Create, fetch, and update conversation
    conv = client.post(
        f"/api/projects/{pid}/conversations",
        json={
            "original_content": (
                "Users must register before purchasing. "
                "Users must be able to purchase products without creating an account. "
                "The site should load quickly and launch ASAP."
            )
        },
        headers=auth_headers,
    )
    assert conv.status_code == 201
    cid = conv.json()["id"]

    got_conv = client.get(f"/api/conversations/{cid}", headers=auth_headers)
    assert got_conv.status_code == 200
    upd_conv = client.put(
        f"/api/conversations/{cid}",
        json={"source_filename": "client-notes.txt"},
        headers=auth_headers,
    )
    assert upd_conv.status_code == 200
    assert upd_conv.json()["source_filename"] == "client-notes.txt"

    # Run deterministic analysis
    analysis = client.post(
        f"/api/analysis/{pid}",
        json={"conversation_id": cid},
        headers=auth_headers,
    )
    assert analysis.status_code == 200
    body = analysis.json()
    assert len(body["ambiguities"]) >= 1
    assert len(body["conflicts"]) >= 1

    # Ambiguity CRUD & resolve
    amb_id = body["ambiguities"][0]["id"]
    ambs = client.get(f"/api/projects/{pid}/ambiguities", headers=auth_headers)
    assert ambs.status_code == 200 and len(ambs.json()) >= 1
    assert client.get(f"/api/ambiguities/{amb_id}", headers=auth_headers).status_code == 200
    amb_upd = client.put(
        f"/api/ambiguities/{amb_id}",
        json={"severity": "low"},
        headers=auth_headers,
    )
    assert amb_upd.status_code == 200 and amb_upd.json()["severity"] == "low"
    amb_res = client.post(
        f"/api/ambiguities/{amb_id}/resolve",
        json={"resolution_note": "Client confirmed < 1.5s SLA."},
        headers=auth_headers,
    )
    assert amb_res.status_code == 200 and amb_res.json()["resolution_status"] == "resolved"
    assert client.delete(f"/api/ambiguities/{amb_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/ambiguities/{amb_id}", headers=auth_headers).status_code == 404

    # Conflict CRUD & resolve
    conf_id = body["conflicts"][0]["id"]
    confs = client.get(f"/api/projects/{pid}/conflicts", headers=auth_headers)
    assert confs.status_code == 200 and len(confs.json()) >= 1
    assert client.get(f"/api/conflicts/{conf_id}", headers=auth_headers).status_code == 200
    conf_upd = client.put(
        f"/api/conflicts/{conf_id}",
        json={"severity": "medium"},
        headers=auth_headers,
    )
    assert conf_upd.status_code == 200 and conf_upd.json()["severity"] == "medium"
    conf_res = client.post(
        f"/api/conflicts/{conf_id}/resolve",
        json={"resolution_note": "Allow optional guest checkout."},
        headers=auth_headers,
    )
    assert conf_res.status_code == 200 and conf_res.json()["resolution_status"] == "resolved"
    assert client.delete(f"/api/conflicts/{conf_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/conflicts/{conf_id}", headers=auth_headers).status_code == 404

    # Brief generation + manual edit + restore version v1
    b1 = client.post(f"/api/projects/{pid}/brief/generate", headers=auth_headers)
    assert b1.status_code == 200
    orig_summary = b1.json()["executive_summary"]

    b2 = client.put(
        f"/api/projects/{pid}/brief",
        json={"executive_summary": "Edited V2 Executive Summary"},
        headers=auth_headers,
    )
    assert b2.status_code == 200 and b2.json()["executive_summary"] == "Edited V2 Executive Summary"

    versions = client.get(f"/api/projects/{pid}/brief/versions", headers=auth_headers)
    assert versions.status_code == 200 and len(versions.json()) == 2

    restored = client.post(f"/api/projects/{pid}/brief/versions/1/restore", headers=auth_headers)
    assert restored.status_code == 200
    assert restored.json()["executive_summary"] == orig_summary
    versions_after = client.get(f"/api/projects/{pid}/brief/versions", headers=auth_headers)
    assert len(versions_after.json()) == 3

    # Delete conversation works cleanly without deleting project requirements
    assert client.delete(f"/api/conversations/{cid}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/conversations/{cid}", headers=auth_headers).status_code == 404


def test_safe_analysis_reruns_preview_and_transient_retry(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Safe Rerun Project", "project_description": "Preserve confirmed scope"},
        headers=auth_headers,
    )
    pid = proj.json()["id"]

    # Add a manually confirmed requirement & a clarification-linked unclear requirement -> pending_review
    custom_req = client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Confirmed Audit Trail",
            "requirement_description": "Log all financial mutations immutably.",
            "status": "confirmed",
            "priority": "high",
        },
        headers=auth_headers,
    )
    assert custom_req.status_code == 201
    review_req = client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Primary Backup Region",
            "requirement_description": "Backup hosting location TBD.",
            "status": "unclear",
            "priority": "medium",
        },
        headers=auth_headers,
    )
    assert review_req.status_code == 201
    clar = client.post(
        f"/api/projects/{pid}/clarifications",
        json={
            "requirement_id": review_req.json()["id"],
            "question": "Which region hosts primary backups?",
            "reason": "Compliance",
        },
        headers=auth_headers,
    )
    assert clar.status_code == 201
    ans_res = client.put(
        f"/api/clarifications/{clar.json()['id']}/answer",
        json={"answer": "eu-west-1 Ireland"},
        headers=auth_headers,
    )
    assert ans_res.status_code == 200

    # Preview mode does not persist any new requirements to DB
    preview = client.post(
        f"/api/analysis/{pid}/preview",
        json={"content": "Users must register and export monthly CSV reports."},
        headers=auth_headers,
    )
    assert preview.status_code == 200
    assert preview.json()["mode"] == "preview"
    assert preview.json()["preserved_confirmed_count"] == 1
    reqs_after_preview = client.get(f"/api/projects/{pid}/requirements", headers=auth_headers).json()
    assert len(reqs_after_preview) == 2
    assert {r["requirement_title"] for r in reqs_after_preview} == {"Confirmed Audit Trail", "Primary Backup Region"}

    # Safe merge rerun preserves confirmed + pending_review requirements + answered clarification
    rerun = client.post(
        f"/api/analysis/{pid}",
        json={"content": "Users must register and export monthly CSV reports."},
        headers=auth_headers,
    )
    assert rerun.status_code == 200
    assert rerun.json()["preserved_confirmed_count"] == 2
    titles = {r["requirement_title"] for r in rerun.json()["requirements"]}
    assert "Confirmed Audit Trail" in titles
    assert "Primary Backup Region" in titles
    assert len(titles) >= 3
    answered_qs = [q for q in rerun.json()["clarification_questions"] if q["answer"] == "eu-west-1 Ireland"]
    assert len(answered_qs) == 1

    # Replace mode without confirmation is rejected
    unconfirmed_replace = client.post(
        f"/api/analysis/{pid}",
        json={"content": "Only basic admin login is required.", "mode": "replace", "confirm_replace": False},
        headers=auth_headers,
    )
    assert unconfirmed_replace.status_code == 400

    # Replace mode WITH explicit confirmation succeeds and preserves history
    confirmed_replace = client.post(
        f"/api/analysis/{pid}",
        json={"content": "Only basic admin login is required.", "mode": "replace", "confirm_replace": True},
        headers=auth_headers,
    )
    assert confirmed_replace.status_code == 200
    assert len(client.get(f"/api/analysis/{pid}/history", headers=auth_headers).json()) == 3

    # Transient retry & prose-wrapped JSON recovery + provider status without leaking keys
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-retry-key-value")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "false")
    get_settings.cache_clear()

    call_count = {"n": 0}
    llm_payload = {
        "project_summary": "Recovered after transient 503.",
        "requirements": {
            "functional": [
                {
                    "requirement_title": "Admin SSO Login",
                    "requirement_description": "Admins sign in via SSO.",
                    "requirement_type": "functional",
                    "category": "Security",
                    "priority": "high",
                    "confidence_score": 0.9,
                    "status": "confirmed",
                    "source_reference": "Admin SSO",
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

    class Transient503:
        status_code = 503

        def raise_for_status(self):
            import httpx
            raise httpx.HTTPStatusError("503 Unavailable", request=None, response=self)

    class ProseWrappedSuccess:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            wrapped = f"Here is the analysis JSON:\n{json.dumps(llm_payload)}\nLet me know if you need edits."
            return {"candidates": [{"content": {"parts": [{"text": wrapped}]}}]}

    class FlakyClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            call_count["n"] += 1
            if call_count["n"] == 1:
                return Transient503()
            return ProseWrappedSuccess()

    monkeypatch.setattr(ai_service.httpx, "Client", FlakyClient)
    retry_res = client.post(
        f"/api/analysis/{pid}",
        json={"content": "Admins must authenticate using enterprise SSO."},
        headers=auth_headers,
    )
    assert retry_res.status_code == 200
    assert call_count["n"] == 2
    assert retry_res.json()["is_fallback"] is False

    status_res = client.get("/api/analysis/providers/status", headers=auth_headers)
    assert status_res.status_code == 200
    assert status_res.json()["gemini_configured"] is True
    assert "secret-retry-key-value" not in status_res.text
