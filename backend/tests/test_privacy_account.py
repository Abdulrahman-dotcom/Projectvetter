"""Phase 7 tests: data export, account deletion with Storage cleanup, and recursive listing."""

from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.auth.jwt import CurrentUser
from app.config import Settings
from app.db.repository import InMemoryDataStore, SupabaseDataStore, get_data_store
from app.main import app
from tests.conftest import make_auth_headers
from tests.test_phase2_vetting import make_rich_docx


def test_export_and_delete_account_removes_data_and_storage() -> None:
    client = TestClient(app)
    store = get_data_store()
    assert isinstance(store, InMemoryDataStore)

    user_a = "user-privacy-a"
    user_b = "user-privacy-b"
    headers_a = make_auth_headers(user_id=user_a, email="ada_privacy@example.com")
    headers_b = make_auth_headers(user_id=user_b, email="tunde_privacy@example.com")

    # Both users create projects and upload a chapter.
    proj_a = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"topic": "Ada Final Year Project", "school": "UNILAG", "department": "CS"},
    )
    assert proj_a.status_code == 201
    ch_a = proj_a.json()["chapters"][0]["id"]

    proj_b = client.post(
        "/api/v1/projects",
        headers=headers_b,
        json={"topic": "Tunde Final Year Project", "school": "OAU", "department": "EEE"},
    )
    assert proj_b.status_code == 201
    ch_b = proj_b.json()["chapters"][0]["id"]

    up_a = client.post(
        f"/api/v1/chapters/{ch_a}/versions",
        headers=headers_a,
        files={
            "file": (
                "chapter1.docx",
                make_rich_docx(include_citations=True),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up_a.status_code == 201

    up_b = client.post(
        f"/api/v1/chapters/{ch_b}/versions",
        headers=headers_b,
        files={
            "file": (
                "chapter1.docx",
                make_rich_docx(include_citations=True),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up_b.status_code == 201

    assert any(k.startswith(f"{user_a}/") for k in store._storage)
    assert any(k.startswith(f"{user_b}/") for k in store._storage)

    # User A exports their data.
    exp = client.get("/api/v1/me/export", headers=headers_a)
    assert exp.status_code == 200
    body = exp.json()
    assert body["profile"]["email"] == "ada_privacy@example.com"
    assert body["project"]["topic"] == "Ada Final Year Project"
    assert isinstance(body["latest_reports"], list)

    # User A deletes their account.
    deleted = client.delete("/api/v1/me", headers=headers_a)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # User A's project and Storage files are gone.
    assert not any(k.startswith(f"{user_a}/") for k in store._storage)
    cur_a = client.get("/api/v1/projects/current", headers=headers_a)
    assert cur_a.status_code == 200
    assert cur_a.json() is None

    # User B's project and Storage files remain untouched.
    assert any(k.startswith(f"{user_b}/") for k in store._storage)
    cur_b = client.get("/api/v1/projects/current", headers=headers_b)
    assert cur_b.status_code == 200
    assert cur_b.json()["topic"] == "Tunde Final Year Project"


@pytest.mark.anyio
async def test_supabase_storage_recursive_list_finds_nested_files() -> None:
    """Verify nested folder traversal finds {user_id}/{project_id}/ch1/v1.docx."""
    tree: dict[str, list[dict[str, Any]]] = {
        "u1/": [{"name": "proj1", "id": None}],
        "u1/proj1/": [{"name": "ch1", "id": None}],
        "u1/proj1/ch1/": [
            {"name": "v1-123.docx", "id": "obj-1"},
            {"name": "v2-456.pdf", "id": "obj-2"},
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        payload = httpx.Response(200, json=[])
        if request.url.path.endswith("/storage/v1/object/list/chapters"):
            import json

            prefix = json.loads(request.content.decode())["prefix"]
            return httpx.Response(200, json=tree.get(prefix, []))
        return payload

    store = SupabaseDataStore(
        Settings(
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-key",
            storage_bucket="chapters",
        )
    )
    user = CurrentUser(user_id="u1", email="u1@example.com", access_token="tok")  # noqa: S106

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        paths = await store._list_storage_paths_recursive(client, user, "u1")

    assert paths == ["u1/proj1/ch1/v1-123.docx", "u1/proj1/ch1/v2-456.pdf"]
