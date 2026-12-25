from typing import Any

from fastapi import APIRouter, Depends

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.schemas.profile import DeleteAccountResponse, ProfileResponse, ProfileUpdate

router = APIRouter(tags=["profile"])


@router.get("/me", response_model=ProfileResponse)
async def get_me(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ProfileResponse:
    return await store.get_profile(user)


@router.patch("/me", response_model=ProfileResponse)
async def update_me(
    body: ProfileUpdate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ProfileResponse:
    return await store.update_profile(user, body)


@router.get("/me/export")
async def export_my_data(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> dict[str, Any]:
    profile = await store.get_profile(user)
    project = await store.get_current_project(user)
    reports: list[dict[str, Any]] = []
    if project is not None:
        for ch in project.chapters:
            rep = await store.get_latest_report(user, ch.id)
            if rep is not None:
                reports.append(rep.model_dump(mode="json"))
    return {
        "profile": profile.model_dump(mode="json"),
        "project": project.model_dump(mode="json") if project else None,
        "latest_reports": reports,
    }


@router.delete("/me", response_model=DeleteAccountResponse)
async def delete_me(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> DeleteAccountResponse:
    await store.delete_user_data(user)
    return DeleteAccountResponse(
        deleted=True,
        message="Your profile, projects, and uploaded chapter files have been permanently deleted.",
    )
