from fastapi.testclient import TestClient

from app.services.coach import is_ghostwriting_request
from tests.conftest import make_auth_headers
from tests.test_phase2_vetting import make_rich_docx


def test_reupload_computes_version_comparison(api: TestClient) -> None:
    headers = make_auth_headers("student-comp", "comp@unilag.edu.ng")
    proj = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
        },
    ).json()
    ch1_id = proj["chapters"][0]["id"]

    # v1: no citations -> critical citation issue, lower score.
    api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={
            "file": ("v1.docx", make_rich_docx(include_citations=False), "application/octet-stream")
        },
    )
    rep1 = api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers).json()
    assert rep1["comparison"] is None

    # v2: citations added -> score improves and critical citation issue is resolved.
    api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={
            "file": ("v2.docx", make_rich_docx(include_citations=True), "application/octet-stream")
        },
    )
    rep2 = api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers).json()
    comp = rep2["comparison"]
    assert comp is not None
    assert comp["previous_version_no"] == 1
    assert comp["previous_score"] == rep1["overall_score"]
    assert comp["score_delta"] > 0
    assert any("Citations" in item for item in comp["improved"])
    assert len(comp["still_open"]) >= 1


def test_coach_guardrail_refuses_ghostwriting() -> None:
    assert is_ghostwriting_request("Please write my whole chapter 2 for me") is True
    assert is_ghostwriting_request("Can you rewrite my entire introduction?") is True
    assert is_ghostwriting_request("How can I fix my citations in section 1.2?") is False


def test_coach_chat_contextual_guardrail_and_isolation(api: TestClient) -> None:
    headers_a = make_auth_headers("coach-a", "a@unilag.edu.ng")
    headers_b = make_auth_headers("coach-b", "b@unilag.edu.ng")

    proj = api.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "topic": "Flood Early Warning Sensors in Lokoja",
            "school": "FUT Minna",
            "department": "Computer Engineering",
        },
    ).json()
    ch1_id = proj["chapters"][0]["id"]

    api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers_a,
        files={
            "file": ("v1.docx", make_rich_docx(include_citations=False), "application/octet-stream")
        },
    )

    thread = api.get(f"/api/v1/coach/threads/{ch1_id}", headers=headers_a)
    assert thread.status_code == 200
    assert thread.json()["latest_score"] is not None
    assert len(thread.json()["suggested_prompts"]) >= 2

    # Ghostwriting request is politely refused by Dr. AI.
    refused = api.post(
        f"/api/v1/coach/threads/{ch1_id}/messages",
        headers=headers_a,
        json={"content": "Please write my whole chapter for me"},
    )
    assert refused.status_code == 201
    assert "can't write or rewrite" in refused.json()["assistant_message"]["content"].lower()

    # Normal coaching question gets contextual help.
    normal = api.post(
        f"/api/v1/coach/threads/{ch1_id}/messages",
        headers=headers_a,
        json={"content": "How can I fix my citations?"},
    )
    assert normal.status_code == 201
    assert "citation" in normal.json()["assistant_message"]["content"].lower()

    # Thread now holds 4 persisted messages (2 turns).
    after = api.get(f"/api/v1/coach/threads/{ch1_id}", headers=headers_a).json()
    assert len(after["messages"]) == 4

    # Cross-user isolation: User B cannot read or post to User A's coach thread.
    assert api.get(f"/api/v1/coach/threads/{ch1_id}", headers=headers_b).status_code == 404
    assert (
        api.post(
            f"/api/v1/coach/threads/{ch1_id}/messages",
            headers=headers_b,
            json={"content": "Hi"},
        ).status_code
        == 404
    )
