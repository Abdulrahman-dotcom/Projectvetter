from fastapi.testclient import TestClient

from tests.conftest import make_auth_headers
from tests.test_phase2_vetting import make_rich_docx


def test_security_headers_present_on_api_responses(api: TestClient) -> None:
    res = api.get("/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in res.headers.get("permissions-policy", "")


def test_two_user_isolation_across_all_protected_routes(api: TestClient) -> None:
    headers_a = make_auth_headers("iso-user-a", "a@unilag.edu.ng")
    headers_b = make_auth_headers("iso-user-b", "b@unilag.edu.ng")

    proj = api.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
        },
    ).json()
    proj_id = proj["id"]
    ch1_id = proj["chapters"][0]["id"]

    up = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers_a,
        files={
            "file": ("ch1.docx", make_rich_docx(include_citations=True), "application/octet-stream")
        },
    )
    assert up.status_code == 201
    version_id = up.json()["id"]
    job_id = up.json()["job_id"]

    # User B must receive 404 on every GET route owned by User A, and unauthenticated gets 401.
    get_paths = [
        f"/api/v1/projects/{proj_id}/chapters",
        f"/api/v1/projects/{proj_id}/readiness",
        f"/api/v1/chapters/{ch1_id}",
        f"/api/v1/chapters/{ch1_id}/versions",
        f"/api/v1/chapters/{ch1_id}/report",
        f"/api/v1/versions/{version_id}/report",
        f"/api/v1/jobs/{job_id}",
        f"/api/v1/coach/threads/{ch1_id}",
        f"/api/v1/projects/{proj_id}/export/readiness.pdf",
        f"/api/v1/projects/{proj_id}/export/slides.pptx",
        f"/api/v1/projects/{proj_id}/export/questions.pdf",
        f"/api/v1/projects/{proj_id}/export/questions.docx",
        f"/api/v1/projects/{proj_id}/export/all.zip",
        f"/api/v1/chapters/{ch1_id}/export/report.pdf",
        f"/api/v1/chapters/{ch1_id}/export/report.docx",
    ]
    for path in get_paths:
        assert api.get(path, headers=headers_b).status_code == 404, f"IDOR leak on GET {path}"
        assert api.get(path).status_code == 401, f"Missing auth on GET {path}"

    # User B must also be blocked from mutating User A's project, chapter, or coach thread.
    assert (
        api.patch(
            f"/api/v1/projects/{proj_id}", headers=headers_b, json={"topic": "Hacked"}
        ).status_code
        == 404
    )
    assert (
        api.patch(
            f"/api/v1/chapters/{ch1_id}", headers=headers_b, json={"title": "Hacked"}
        ).status_code
        == 404
    )
    assert (
        api.post(
            f"/api/v1/chapters/{ch1_id}/mark-ready",
            headers=headers_b,
            json={"ready": True, "acknowledge_below_threshold": True},
        ).status_code
        == 404
    )
    assert (
        api.post(
            f"/api/v1/coach/threads/{ch1_id}/messages",
            headers=headers_b,
            json={"content": "Hi"},
        ).status_code
        == 404
    )
