from fastapi.testclient import TestClient


def test_requirement_crud_and_document_upload(client: TestClient, auth_headers: dict[str, str]):
    project_res = client.post(
        "/api/projects",
        json={"project_name": "Portal", "project_description": "Client portal"},
        headers=auth_headers,
    )
    project_id = project_res.json()["id"]

    # Upload a plain-text specification file
    upload_res = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        files={"file": ("notes.txt", b"Clients should log in and download invoices.", "text/plain")},
        data={"save_immediately": "true"},
        headers=auth_headers,
    )
    assert upload_res.status_code == 201
    assert "download invoices" in upload_res.json()["extracted_text"]
    assert upload_res.json()["conversation"]["input_type"] == "document"

    # Unsupported file type rejected
    bad_upload = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=auth_headers,
    )
    assert bad_upload.status_code == 400

    # Oversized file (> 5MB) rejected
    oversized = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        files={"file": ("big.txt", b"a" * (5 * 1024 * 1024 + 10), "text/plain")},
        headers=auth_headers,
    )
    assert oversized.status_code == 400

    # Corrupt PDF and corrupt DOCX return 400 rather than 500
    corrupt_pdf = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        files={"file": ("broken.pdf", b"%PDF-corrupt-garbage", "application/pdf")},
        headers=auth_headers,
    )
    assert corrupt_pdf.status_code == 400

    corrupt_docx = client.post(
        f"/api/projects/{project_id}/conversations/upload",
        files={"file": ("broken.docx", b"not-a-zip-docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=auth_headers,
    )
    assert corrupt_docx.status_code == 400

    # Create, update, validate, and delete a requirement
    req_res = client.post(
        f"/api/projects/{project_id}/requirements",
        json={
            "requirement_title": "Invoice PDF download",
            "requirement_description": "Clients can download monthly PDF invoices.",
            "requirement_type": "functional",
            "category": "Functional",
            "priority": "high",
            "status": "unclear",
        },
        headers=auth_headers,
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    upd = client.put(
        f"/api/requirements/{req_id}",
        json={"priority": "medium"},
        headers=auth_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["priority"] == "medium"

    val = client.post(f"/api/requirements/{req_id}/validate", headers=auth_headers)
    assert val.status_code == 200
    assert val.json()["status"] == "confirmed"

    delete = client.delete(f"/api/requirements/{req_id}", headers=auth_headers)
    assert delete.status_code == 204
