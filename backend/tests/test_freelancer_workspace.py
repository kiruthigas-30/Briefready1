import io
import zipfile

from fastapi.testclient import TestClient


def _build_minimal_xlsx(sheets: list[tuple[str, list[list[str]]]]) -> bytes:
    """Create a valid minimal OOXML .xlsx workbook in memory using stdlib zipfile."""
    shared_strings: list[str] = []
    shared_index: dict[str, int] = {}

    def intern(text: str) -> int:
        if text not in shared_index:
            shared_index[text] = len(shared_strings)
            shared_strings.append(text)
        return shared_index[text]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, (_, rows) in enumerate(sheets, start=1):
            row_xml_parts: list[str] = []
            for r_i, row in enumerate(rows, start=1):
                cell_parts: list[str] = []
                for c_i, value in enumerate(row):
                    col_letter = chr(ord("A") + c_i)
                    s_idx = intern(value)
                    cell_parts.append(
                        f'<c r="{col_letter}{r_i}" t="s"><v>{s_idx}</v></c>'
                    )
                row_xml_parts.append(f'<row r="{r_i}">{"".join(cell_parts)}</row>')
            sheet_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
                "</worksheet>"
            )
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", sheet_xml)

        sst_items = "".join(f"<si><t>{text}</t></si>" for text in shared_strings)
        shared_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f"{sst_items}"
            "</sst>"
        )
        zf.writestr("xl/sharedStrings.xml", shared_xml)
    return buf.getvalue()


def _create_project(client: TestClient, auth_headers: dict[str, str], name: str = "Freelancer Brief") -> int:
    res = client.post(
        "/api/projects",
        headers=auth_headers,
        json={
            "project_name": name,
            "project_description": "Client scope portal",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_xlsx_upload_extraction_listing_and_corrupt_rejection(
    client: TestClient,
    auth_headers: dict[str, str],
):
    project_id = _create_project(client, auth_headers, "Excel Scope Project")
    xlsx_bytes = _build_minimal_xlsx(
        [
            (
                "Sheet1",
                [
                    ["Feature", "Requirement", "Priority"],
                    ["Client Portal", "Clients must sign in with email SSO and download PDFs.", "high"],
                    ["Dashboard", "Make the reporting dashboard intuitive and fast.", "medium"],
                ],
            )
        ]
    )

    upload_res = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        headers=auth_headers,
        files={
            "file": (
                "requirements.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload_res.status_code == 201, upload_res.text
    payload = upload_res.json()
    assert payload["filename"] == "requirements.xlsx"
    assert "Client Portal" in payload["extracted_text"]
    assert "email SSO" in payload["extracted_text"]

    list_res = client.get(f"/api/projects/{project_id}/files", headers=auth_headers)
    assert list_res.status_code == 200
    files = list_res.json()
    assert len(files) == 1
    assert files[0]["original_filename"] == "requirements.xlsx"
    file_id = files[0]["id"]

    del_res = client.delete(f"/api/files/{file_id}", headers=auth_headers)
    assert del_res.status_code == 204

    list_after = client.get(f"/api/projects/{project_id}/files", headers=auth_headers)
    assert list_after.status_code == 200
    assert list_after.json() == []

    bad_res = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        headers=auth_headers,
        files={
            "file": (
                "broken.xlsx",
                b"not-a-valid-zip-workbook",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert bad_res.status_code == 400


def test_evidence_fields_assumption_safety_quality_scores_and_clarification_flow(
    client: TestClient,
    auth_headers: dict[str, str],
):
    project_id = _create_project(client, auth_headers, "E-Commerce Portal")

    analysis_res = client.post(
        f"/api/analysis/{project_id}",
        headers=auth_headers,
        json={
            "content": (
                "We need user authentication with email and password, plus an admin dashboard "
                "with fast analytics and checkout payments. Timeline is flexible."
            ),
            "mode": "safe_merge",
        },
    )
    assert analysis_res.status_code == 200, analysis_res.text
    analysis = analysis_res.json()

    # Evidence fields and quality score explanations are present
    reqs = analysis["requirements"]
    assert len(reqs) >= 1
    for req in reqs:
        assert "original_statement" in req
        assert "evidence_source" in req
        assert "classification_reason" in req
        assert "recommended_clarification_question" in req

    metrics = analysis["quality_metrics"]
    assert metrics["clarity_explanation"]
    assert metrics["completeness_explanation"]
    assert metrics["testability_explanation"]
    assert isinstance(metrics["improvement_actions"], list)

    # Assumptions must never be automatically classified as confirmed
    create_assumption = client.post(
        f"/api/projects/{project_id}/requirements",
        headers=auth_headers,
        json={
            "requirement_title": "Stripe assumed as default payment processor",
            "requirement_description": "Assumed Stripe Checkout for online payments.",
            "category": "Functional",
            "priority": "high",
            "status": "assumption",
            "original_statement": "checkout payments",
            "evidence_source": "Client request line 1",
            "classification_reason": "Gateway provider not explicitly specified by client.",
            "recommended_clarification_question": "Which payment gateway provider do you prefer?",
        },
    )
    assert create_assumption.status_code == 201, create_assumption.text
    assumption_req = create_assumption.json()
    assert assumption_req["status"] == "assumption"

    # Latest analysis reflects assumption count live
    latest_res = client.get(f"/api/analysis/{project_id}", headers=auth_headers)
    assert latest_res.status_code == 200
    assert latest_res.json()["counts"]["assumption"] >= 1

    # Clarification creation, editing, history, and answering
    clar_create = client.post(
        f"/api/projects/{project_id}/clarifications",
        headers=auth_headers,
        json={
            "requirement_id": assumption_req["id"],
            "question": "Which payment provider should we integrate?",
            "reason": "Needed before gateway integration.",
        },
    )
    assert clar_create.status_code == 201, clar_create.text
    clar = clar_create.json()
    assert clar["requirement_id"] == assumption_req["id"]

    clar_edit = client.put(
        f"/api/clarifications/{clar['id']}",
        headers=auth_headers,
        json={
            "question": "Which payment gateway provider do you prefer (Stripe or Razorpay)?",
            "reason": "Clarify billing region support.",
        },
    )
    assert clar_edit.status_code == 200, clar_edit.text
    edited_clar = clar_edit.json()
    assert "Razorpay" in edited_clar["question"]
    assert any(h["action"] == "edited_question" for h in edited_clar["history"])

    clar_answer = client.put(
        f"/api/clarifications/{clar['id']}/answer",
        headers=auth_headers,
        json={"answer": "Use Stripe with webhooks."},
    )
    assert clar_answer.status_code == 200
    assert clar_answer.json()["status"] == "answered"


def _get_project_requirement(
    client: TestClient,
    auth_headers: dict[str, str],
    project_id: int,
    requirement_id: int,
) -> dict:
    res = client.get(f"/api/projects/{project_id}/requirements", headers=auth_headers)
    assert res.status_code == 200, res.text
    for item in res.json():
        if item["id"] == requirement_id:
            return item
    raise AssertionError(f"Requirement {requirement_id} not found in project {project_id}")


def test_ambiguity_resolve_updates_linked_requirement_and_dismiss_does_not_confirm(
    client: TestClient,
    auth_headers: dict[str, str],
):
    project_one = _create_project(client, auth_headers, "Ambiguity Resolve Project")
    analysis_one = client.post(
        f"/api/analysis/{project_one}",
        headers=auth_headers,
        json={
            "content": "The analytics portal should load fast and feel intuitive for team leads.",
            "mode": "safe_merge",
        },
    )
    assert analysis_one.status_code == 200, analysis_one.text
    ambs_one = [a for a in analysis_one.json()["ambiguities"] if a.get("requirement_id") is not None]
    assert len(ambs_one) >= 1, analysis_one.json()["ambiguities"]
    amb_resolve = ambs_one[0]

    req_one_before = _get_project_requirement(
        client, auth_headers, project_one, amb_resolve["requirement_id"]
    )
    assert req_one_before["status"] != "confirmed"

    # Resolve with clarification note -> updates linked requirement & preserves prior status in history
    resolved = client.post(
        f"/api/ambiguities/{amb_resolve['id']}/resolve",
        headers=auth_headers,
        json={
            "resolution_note": "Dashboard analytics charts must render under 2 seconds p95.",
            "update_linked_requirement": True,
            "confirm_requirement": True,
        },
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["resolution_status"] == "resolved"

    req_one_after = _get_project_requirement(
        client, auth_headers, project_one, amb_resolve["requirement_id"]
    )
    assert req_one_after["status"] == "confirmed"
    assert "under 2 seconds p95" in req_one_after["requirement_description"]
    assert any(
        entry.get("action") == "ambiguity_resolved"
        and entry.get("previous_status") == req_one_before["status"]
        for entry in req_one_after["change_history"]
    )

    # Dismissing ambiguity must NEVER silently confirm the linked requirement
    project_two = _create_project(client, auth_headers, "Ambiguity Dismiss Project")
    analysis_two = client.post(
        f"/api/analysis/{project_two}",
        headers=auth_headers,
        json={
            "content": "The reporting portal should load fast and feel intuitive for managers.",
            "mode": "safe_merge",
        },
    )
    assert analysis_two.status_code == 200, analysis_two.text
    ambs_two = [a for a in analysis_two.json()["ambiguities"] if a.get("requirement_id") is not None]
    assert len(ambs_two) >= 1, analysis_two.json()["ambiguities"]
    amb_dismiss = ambs_two[0]

    req_two_before = _get_project_requirement(
        client, auth_headers, project_two, amb_dismiss["requirement_id"]
    )

    dismissed = client.put(
        f"/api/ambiguities/{amb_dismiss['id']}",
        headers=auth_headers,
        json={"resolution_status": "dismissed"},
    )
    assert dismissed.status_code == 200, dismissed.text
    assert dismissed.json()["resolution_status"] == "dismissed"

    req_two_after = _get_project_requirement(
        client, auth_headers, project_two, amb_dismiss["requirement_id"]
    )
    assert req_two_after["status"] == req_two_before["status"]
