"""Phase 9 tests: in-app feedback submission and Try-with-a-sample-chapter flow."""

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import make_auth_headers


def test_submit_feedback_valid_and_validation() -> None:
    client = TestClient(app)
    headers = make_auth_headers("fb-user-1", "fb1@unilag.edu.ng")

    # Unauthenticated rejected.
    unauth = client.post("/api/v1/feedback", json={"page": "/", "message": "Great app!"})
    assert unauth.status_code == 401

    # Too short rejected.
    short = client.post("/api/v1/feedback", headers=headers, json={"page": "/", "message": "ok"})
    assert short.status_code == 422

    # Valid feedback accepted.
    ok = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"page": "/chapters", "message": "Love how fast the PDF review works!"},
    )
    assert ok.status_code == 201
    assert ok.json()["received"] is True


def test_try_sample_chapter_creates_project_and_report() -> None:
    client = TestClient(app)
    headers = make_auth_headers("sample-user-1", "sample1@ui.edu.ng")

    res = client.post("/api/v1/projects/sample", headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["report_ready"] is True

    # Report is immediately viewable.
    report = client.get(f"/api/v1/chapters/{data['chapter_id']}/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["overall_score"] >= 0
