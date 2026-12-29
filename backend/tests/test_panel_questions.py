"""Tests for chapter-grounded likely defense panel questions, DB caching, and exports."""

import io
import zipfile

from docx import Document
from fastapi.testclient import TestClient

from tests.conftest import make_auth_headers


def _make_docx(text: str) -> bytes:
    doc = Document()
    doc.add_heading("Chapter Draft", level=1)
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _create_project_with_chapters(client: TestClient, headers: dict[str, str]) -> dict:
    res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Microgrid Load Forecasting for Rural Clinics in Ogun State",
            "school": "Federal University of Agriculture, Abeokuta",
            "department": "Electrical and Electronics Engineering",
            "supervisor_name": "Dr. A. Adeyemi",
        },
    )
    assert res.status_code == 201
    project = res.json()

    chapter_texts = [
        (
            "Rural primary health clinics in Ogun State experience frequent grid outages "
            "that disrupt vaccine cold chains. This study models solar microgrid load "
            "demand using hourly smart-meter logs."
        ),
        (
            "Prior load forecasting studies by Okonkwo (2022) and Bello (2023) used "
            "ARIMA models on urban substations, leaving rural clinic refrigeration "
            "spikes under-explored."
        ),
        (
            "We collected twelve months of 15-minute inverter telemetry across four "
            "health centers and trained an LSTM network evaluated with RMSE and MAPE "
            "cross-validation."
        ),
        (
            "The LSTM model achieved 4.8% MAPE during peak dry-season afternoons, "
            "outperforming persistence baselines by 31% across all four monitored clinics."
        ),
        (
            "Deploying lightweight edge forecasting on clinic charge controllers can cut "
            "diesel generator runtime by 22%. Future work should incorporate seasonal "
            "rainfall telemetry."
        ),
    ]
    for ch, body in zip(project["chapters"], chapter_texts, strict=True):
        up = client.post(
            f"/api/v1/chapters/{ch['id']}/versions",
            headers=headers,
            files={
                "file": (
                    f"chapter_{ch['number']}.docx",
                    _make_docx(body),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert up.status_code == 201
    return project


def test_panel_questions_get_does_not_call_llm_and_post_caches(api: TestClient) -> None:
    headers = make_auth_headers("panel-user-1", "student1@uni.edu.ng")
    project = _create_project_with_chapters(api, headers)
    pid = project["id"]

    # GET before generation returns not_generated with zero questions.
    get_before = api.get(f"/api/v1/projects/{pid}/panel-questions", headers=headers)
    assert get_before.status_code == 200
    body_before = get_before.json()
    assert body_before["status"] == "not_generated"
    assert body_before["questions"] == []
    expected_disclaimer = "Practice questions, not a prediction of what your panel will ask."
    assert body_before["disclaimer"] == expected_disclaimer

    # POST generates ~15 grounded questions from actual chapter text.
    gen = api.post(f"/api/v1/projects/{pid}/panel-questions", headers=headers)
    assert gen.status_code == 200
    body_gen = gen.json()
    assert body_gen["status"] == "ready"
    assert body_gen["cached"] is False
    assert body_gen["generations_used_today"] == 1
    assert len(body_gen["questions"]) == 15
    chapters_covered = {q["chapter_number"] for q in body_gen["questions"]}
    assert chapters_covered == {1, 2, 3, 4, 5}
    for q in body_gen["questions"]:
        assert q["answer_hint"]
        assert q["question"]
    # Verify grounding in actual chapter text (e.g., Ogun State / LSTM / MAPE / diesel).
    all_q_text = " ".join(q["question"] for q in body_gen["questions"])
    assert any(term in all_q_text for term in ("Ogun", "LSTM", "MAPE", "ARIMA", "diesel"))

    # Subsequent GET and POST return cached result without incrementing daily usage.
    get_after = api.get(f"/api/v1/projects/{pid}/panel-questions", headers=headers)
    assert get_after.status_code == 200
    assert get_after.json()["cached"] is True
    assert len(get_after.json()["questions"]) == 15

    post_again = api.post(f"/api/v1/projects/{pid}/panel-questions", headers=headers)
    assert post_again.status_code == 200
    assert post_again.json()["cached"] is True
    assert post_again.json()["generations_used_today"] == 1

    # Exports (PDF, DOCX, ZIP) succeed using the cached questions.
    pdf_res = api.get(f"/api/v1/projects/{pid}/export/questions.pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")

    docx_res = api.get(f"/api/v1/projects/{pid}/export/questions.docx", headers=headers)
    assert docx_res.status_code == 200
    doc = Document(io.BytesIO(docx_res.content))
    full_docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Practice questions, not a prediction of what your panel will ask." in full_docx_text
    assert "What a good answer covers:" in full_docx_text

    zip_res = api.get(f"/api/v1/projects/{pid}/export/all.zip", headers=headers)
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        assert any("LikelyPanelQuestions" in name for name in zf.namelist())

    # User B cannot read User A's panel questions.
    other_headers = make_auth_headers("panel-user-2", "student2@uni.edu.ng")
    denied = api.get(f"/api/v1/projects/{pid}/panel-questions", headers=other_headers)
    assert denied.status_code == 404
