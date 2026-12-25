from fastapi.testclient import TestClient

from tests.conftest import make_auth_headers, make_valid_docx, make_valid_pdf


def test_public_config_returns_defaults(api: TestClient) -> None:
    res = api.get("/api/v1/config/public")
    assert res.status_code == 200
    body = res.json()
    assert body["ready_score_threshold"] == 75
    assert body["payments_enabled"] is False
    assert body["formatting_enabled"] is False
    assert body["max_upload_mb"] == 10
    assert len(body["default_chapter_titles"]) == 5


def test_protected_routes_require_auth(api: TestClient) -> None:
    assert api.get("/api/v1/me").status_code == 401
    assert api.get("/api/v1/projects/current").status_code == 401
    assert api.get("/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_profile_get_update_and_delete(api: TestClient) -> None:
    headers = make_auth_headers("user-a", "ada@unilag.edu.ng")

    me = api.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "ada@unilag.edu.ng"
    assert me.json()["is_founding_student"] is True
    assert me.json()["referral_code"]

    updated = api.patch(
        "/api/v1/me",
        headers=headers,
        json={"full_name": "Ada Okafor", "school": "University of Lagos", "department": "CSC"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Ada Okafor"
    assert updated.json()["school"] == "University of Lagos"

    # Create a project + upload, then delete-my-data and confirm everything is gone.
    proj = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Automated Flood Early Warning Using Low-Cost Sensors",
            "school": "University of Lagos",
            "department": "Computer Science",
            "supervisor_name": "Dr. Musa",
        },
    )
    assert proj.status_code == 201
    ch1_id = proj.json()["chapters"][0]["id"]
    up = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={"file": ("chapter1.docx", make_valid_docx(), "application/octet-stream")},
    )
    assert up.status_code == 201

    exported = api.get("/api/v1/me/export", headers=headers)
    assert exported.status_code == 200
    assert exported.json()["profile"]["full_name"] == "Ada Okafor"
    assert exported.json()["project"]["id"] == proj.json()["id"]

    deleted = api.delete("/api/v1/me", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    assert api.get("/api/v1/projects/current", headers=headers).json() is None
    assert api.get(f"/api/v1/chapters/{ch1_id}", headers=headers).status_code == 404


def test_project_setup_chapters_and_uploads(api: TestClient) -> None:
    headers = make_auth_headers("user-1")

    assert api.get("/api/v1/projects/current", headers=headers).json() is None

    created = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Impact of Solar Microgrids on Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
            "supervisor_name": "Prof. Bello",
        },
    )
    assert created.status_code == 201
    project = created.json()
    assert len(project["chapters"]) == 5
    assert [c["number"] for c in project["chapters"]] == [1, 2, 3, 4, 5]
    assert project["chapters"][0]["status"] == "not_started"

    # Second active project is rejected.
    dup = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Another Project Topic For Testing Conflict",
            "school": "BUK",
            "department": "EEE",
        },
    )
    assert dup.status_code == 409

    # Update project details and rename chapter 1.
    patched = api.patch(
        f"/api/v1/projects/{project['id']}",
        headers=headers,
        json={"supervisor_name": "Dr. Amina Bello"},
    )
    assert patched.status_code == 200
    assert patched.json()["supervisor_name"] == "Dr. Amina Bello"

    ch1_id = project["chapters"][0]["id"]
    renamed = api.patch(
        f"/api/v1/chapters/{ch1_id}",
        headers=headers,
        json={"title": "Chapter 1: Background & Problem Statement"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Chapter 1: Background & Problem Statement"

    # Upload v1 (.docx) and v2 (.pdf).
    v1 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={"file": ("ch1-draft1.docx", make_valid_docx(), "application/octet-stream")},
    )
    assert v1.status_code == 201
    assert v1.json()["version_no"] == 1
    assert v1.json()["file_type"] == "docx"

    v2 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={"file": ("ch1-draft2.pdf", make_valid_pdf(), "application/pdf")},
    )
    assert v2.status_code == 201
    assert v2.json()["version_no"] == 2
    assert v2.json()["file_type"] == "pdf"

    ch1_after = api.get(f"/api/v1/chapters/{ch1_id}", headers=headers).json()
    assert ch1_after["status"] in ("uploaded", "vetting", "needs_fixes", "ready")
    assert ch1_after["current_version_id"] == v2.json()["id"]

    versions = api.get(f"/api/v1/chapters/{ch1_id}/versions", headers=headers).json()
    assert [v["version_no"] for v in versions] == [2, 1]


def test_user_isolation_rls_contract(api: TestClient) -> None:
    """User B must never read, modify, or upload to User A's project or chapters."""
    headers_a = make_auth_headers("user-a", "a@school.edu.ng")
    headers_b = make_auth_headers("user-b", "b@school.edu.ng")

    proj_a = api.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "topic": "User A Private Final Year Project Topic",
            "school": "OAU",
            "department": "Economics",
        },
    ).json()
    ch_a = proj_a["chapters"][0]["id"]
    api.post(
        f"/api/v1/chapters/{ch_a}/versions",
        headers=headers_a,
        files={"file": ("secret.pdf", make_valid_pdf(), "application/pdf")},
    )

    assert api.get("/api/v1/projects/current", headers=headers_b).json() is None
    assert (
        api.patch(
            f"/api/v1/projects/{proj_a['id']}",
            headers=headers_b,
            json={"topic": "Hijacked Topic Name"},
        ).status_code
        == 404
    )
    assert (
        api.get(f"/api/v1/projects/{proj_a['id']}/chapters", headers=headers_b).status_code == 404
    )
    assert api.get(f"/api/v1/chapters/{ch_a}", headers=headers_b).status_code == 404
    assert (
        api.patch(
            f"/api/v1/chapters/{ch_a}", headers=headers_b, json={"title": "Hijacked"}
        ).status_code
        == 404
    )
    assert api.get(f"/api/v1/chapters/{ch_a}/versions", headers=headers_b).status_code == 404
    assert (
        api.post(
            f"/api/v1/chapters/{ch_a}/versions",
            headers=headers_b,
            files={"file": ("intruder.pdf", make_valid_pdf(), "application/pdf")},
        ).status_code
        == 404
    )
