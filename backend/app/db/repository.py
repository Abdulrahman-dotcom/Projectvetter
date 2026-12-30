"""Data access layer: Supabase (with user-JWT RLS) and an in-memory store for tests.

Every user-scoped method takes `CurrentUser` and enforces strict ownership:
- In `SupabaseDataStore`, PostgREST and Storage calls use `user.access_token`
  so Postgres RLS and Storage RLS verify `auth.uid()` on every request.
- In `InMemoryDataStore`, every read/write verifies `owner == user.user_id` so
  tests exercise the exact same isolation contract.
"""

import logging
import re
import uuid
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx
from fastapi import HTTPException, status

from app.auth.jwt import CurrentUser
from app.config import Settings, get_settings
from app.schemas.coach import CoachMessageResponse, CoachRole
from app.schemas.config import (
    DEFAULT_CHAPTERS,
    ChapterDefault,
    ChapterStatus,
    ChapterType,
    FileType,
    PublicConfigResponse,
)
from app.schemas.panel_questions import PanelQuestionItem
from app.schemas.profile import ProfileResponse, ProfileUpdate
from app.schemas.project import (
    ChapterResponse,
    ChapterUpdate,
    ChapterVersionResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.schemas.vetting import (
    RubricScoreItem,
    VersionComparison,
    VettingIssueResponse,
    VettingOutput,
    VettingReportResponse,
)

logger = logging.getLogger("projectvetter.db")


class DataStore(Protocol):
    async def get_public_config(self) -> PublicConfigResponse: ...

    async def get_profile(self, user: CurrentUser) -> ProfileResponse: ...

    async def update_profile(self, user: CurrentUser, data: ProfileUpdate) -> ProfileResponse: ...

    async def is_username_available(self, username: str) -> bool: ...

    async def resolve_login_email(self, username: str) -> str | None: ...

    async def delete_user_data(self, user: CurrentUser) -> None: ...

    async def get_current_project(self, user: CurrentUser) -> ProjectResponse | None: ...

    async def create_project(self, user: CurrentUser, data: ProjectCreate) -> ProjectResponse: ...

    async def update_project(
        self, user: CurrentUser, project_id: str, data: ProjectUpdate
    ) -> ProjectResponse: ...

    async def list_chapters(self, user: CurrentUser, project_id: str) -> list[ChapterResponse]: ...

    async def get_chapter(self, user: CurrentUser, chapter_id: str) -> ChapterResponse: ...

    async def update_chapter(
        self, user: CurrentUser, chapter_id: str, data: ChapterUpdate
    ) -> ChapterResponse: ...

    async def upload_chapter_version(
        self,
        user: CurrentUser,
        chapter_id: str,
        filename: str,
        file_type: FileType,
        content: bytes,
        content_hash: str,
    ) -> ChapterVersionResponse: ...

    async def list_chapter_versions(
        self, user: CurrentUser, chapter_id: str
    ) -> list[ChapterVersionResponse]: ...

    async def get_version_bytes(
        self, user: CurrentUser, version_id: str
    ) -> tuple[ChapterVersionResponse, bytes]: ...

    async def set_chapter_status(
        self, user: CurrentUser, chapter_id: str, new_status: ChapterStatus
    ) -> ChapterResponse: ...

    async def supersede_chapter_issues(self, user: CurrentUser, chapter_id: str) -> None: ...

    async def find_cached_report(
        self,
        *,
        user: CurrentUser,
        text_hash: str,
        chapter_type: ChapterType,
        prompt_version: str,
    ) -> VettingReportResponse | None: ...

    async def clone_cached_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        cached: VettingReportResponse,
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse: ...

    async def save_vetting_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        chapter_type: ChapterType,
        text_hash: str,
        output: VettingOutput,
        model: str,
        prompt_version: str,
        tokens_in: int,
        tokens_out: int,
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse: ...

    async def get_latest_report(
        self, user: CurrentUser, chapter_id: str
    ) -> VettingReportResponse | None: ...

    async def get_version_report(
        self, user: CurrentUser, version_id: str
    ) -> VettingReportResponse | None: ...

    async def mark_chapter_ready(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        ready: bool,
        acknowledge_below_threshold: bool,
    ) -> ChapterResponse: ...

    async def list_coach_messages(
        self, user: CurrentUser, chapter_id: str
    ) -> list[CoachMessageResponse]: ...

    async def add_coach_message(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapter_id: str,
        role: CoachRole,
        content: str,
        tokens: int = 0,
    ) -> CoachMessageResponse: ...

    async def create_feedback(
        self,
        user: CurrentUser,
        page: str,
        message: str,
    ) -> dict[str, Any]: ...

    async def get_cached_panel_questions(
        self,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
    ) -> tuple[list[PanelQuestionItem], str, str] | None: ...

    async def save_cached_panel_questions(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
        questions: list[PanelQuestionItem],
        model: str,
    ) -> str: ...

    async def count_panel_question_generations_today(
        self,
        user: CurrentUser,
    ) -> int: ...


class InMemoryDataStore:
    """In-memory repository used in tests and local dev when Supabase keys are unset."""

    def __init__(self) -> None:
        self._config: dict[str, Any] = {
            "ready_score_threshold": 75,
            "payments_enabled": False,
            "formatting_enabled": False,
            "free_period_ends_at": None,
            "max_upload_mb": 10,
            "default_chapter_titles": [c.model_dump() for c in DEFAULT_CHAPTERS],
        }
        self._profiles: dict[str, ProfileResponse] = {}
        self._projects: dict[str, ProjectResponse] = {}
        self._chapters: dict[str, ChapterResponse] = {}
        self._versions: dict[str, ChapterVersionResponse] = {}
        self._version_paths: dict[str, str] = {}
        self._storage: dict[str, bytes] = {}
        self._reports: dict[str, VettingReportResponse] = {}
        self._report_cache_keys: dict[tuple[str, str, str, str], str] = {}
        self._coach_messages: dict[str, list[CoachMessageResponse]] = {}
        self._feedback: list[dict[str, Any]] = []
        self._panel_questions: dict[
            tuple[str, str, str], tuple[list[PanelQuestionItem], str, str]
        ] = {}
        self._panel_question_events: dict[str, list[datetime]] = {}

    async def get_public_config(self) -> PublicConfigResponse:
        defaults = [
            ChapterDefault.model_validate(item) for item in self._config["default_chapter_titles"]
        ]
        return PublicConfigResponse(
            ready_score_threshold=int(self._config["ready_score_threshold"]),
            payments_enabled=bool(self._config["payments_enabled"]),
            formatting_enabled=bool(self._config["formatting_enabled"]),
            free_period_ends_at=self._config["free_period_ends_at"],
            max_upload_mb=int(self._config["max_upload_mb"]),
            default_chapter_titles=defaults,
        )

    def _default_username_for(self, user: CurrentUser) -> str:
        raw = (user.email or "").split("@")[0].lower()
        clean = re.sub(r"[^a-z0-9_]+", "_", raw).strip("_")[:20]
        if len(clean) < 3:
            clean = f"user_{re.sub(r'[^a-z0-9]+', '', user.user_id.lower())[:8]}"
        if len(clean) < 3:
            clean = f"user_{uuid.uuid4().hex[:6]}"
        candidate = clean
        suffix = 2
        taken = {
            p.username.lower()
            for uid, p in self._profiles.items()
            if uid != user.user_id and p.username
        }
        while candidate.lower() in taken:
            tail = f"_{suffix}"
            candidate = f"{clean[: 20 - len(tail)]}{tail}"
            suffix += 1
        return candidate

    async def get_profile(self, user: CurrentUser) -> ProfileResponse:
        profile = self._profiles.get(user.user_id)
        if profile is None:
            profile = ProfileResponse(
                user_id=user.user_id,
                email=user.email,
                username=self._default_username_for(user),
                is_founding_student=True,
                referral_code=uuid.uuid4().hex[:8].upper(),
                created_at=datetime.now(UTC),
            )
            self._profiles[user.user_id] = profile
        return profile

    async def update_profile(self, user: CurrentUser, data: ProfileUpdate) -> ProfileResponse:
        profile = await self.get_profile(user)
        updates = data.model_dump(exclude_unset=True)
        new_username = updates.get("username")
        if isinstance(new_username, str):
            lower_target = new_username.lower()
            for uid, other in self._profiles.items():
                if (
                    uid != user.user_id
                    and other.username
                    and other.username.lower() == lower_target
                ):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="That username is already taken.",
                    )
        updated = profile.model_copy(update=updates)
        self._profiles[user.user_id] = updated
        return updated

    async def is_username_available(self, username: str) -> bool:
        clean = username.strip().lower()
        return not any(p.username and p.username.lower() == clean for p in self._profiles.values())

    async def resolve_login_email(self, username: str) -> str | None:
        clean = username.strip().lower()
        for p in self._profiles.values():
            if p.username and p.username.lower() == clean:
                return p.email
        return None

    async def delete_user_data(self, user: CurrentUser) -> None:
        self._profiles.pop(user.user_id, None)
        project_ids = [pid for pid, p in self._projects.items() if p.user_id == user.user_id]
        for pid in project_ids:
            self._projects.pop(pid, None)
        chapter_ids = [cid for cid, c in self._chapters.items() if c.project_id in project_ids]
        for cid in chapter_ids:
            self._chapters.pop(cid, None)
            self._coach_messages.pop(cid, None)
        version_ids = [vid for vid, v in self._versions.items() if v.chapter_id in chapter_ids]
        for vid in version_ids:
            self._versions.pop(vid, None)
            self._version_paths.pop(vid, None)
        for rid in [r.id for r in self._reports.values() if r.chapter_id in chapter_ids]:
            self._reports.pop(rid, None)
        for cache_key in [k for k in self._report_cache_keys if k[0] == user.user_id]:
            self._report_cache_keys.pop(cache_key, None)
        prefix = f"{user.user_id}/"
        for storage_key in [k for k in self._storage if k.startswith(prefix)]:
            self._storage.pop(storage_key, None)

    def _chapters_for_project(self, project_id: str) -> list[ChapterResponse]:
        return sorted(
            [c for c in self._chapters.values() if c.project_id == project_id],
            key=lambda c: c.number,
        )

    def _require_project(self, user: CurrentUser, project_id: str) -> ProjectResponse:
        project = self._projects.get(project_id)
        if project is None or project.user_id != user.user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        return project

    def _require_chapter(self, user: CurrentUser, chapter_id: str) -> ChapterResponse:
        chapter = self._chapters.get(chapter_id)
        if chapter is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found.")
        self._require_project(user, chapter.project_id)
        return chapter

    async def get_current_project(self, user: CurrentUser) -> ProjectResponse | None:
        for project in self._projects.values():
            if project.user_id == user.user_id and project.status == "active":
                return project.model_copy(
                    update={"chapters": self._chapters_for_project(project.id)}
                )
        return None

    async def create_project(self, user: CurrentUser, data: ProjectCreate) -> ProjectResponse:
        existing = await self.get_current_project(user)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active project. You can update its details instead.",
            )
        now = datetime.now(UTC)
        project_id = str(uuid.uuid4())
        titles = data.chapter_titles
        chapters: list[ChapterResponse] = []
        for idx, default in enumerate(DEFAULT_CHAPTERS):
            title = titles[idx].strip() if titles else default.title
            chapter = ChapterResponse(
                id=str(uuid.uuid4()),
                project_id=project_id,
                number=default.number,
                title=title or default.title,
                chapter_type=default.chapter_type,
                status="not_started",
                marked_ready_manually=False,
                current_version_id=None,
                updated_at=now,
            )
            self._chapters[chapter.id] = chapter
            chapters.append(chapter)

        project = ProjectResponse(
            id=project_id,
            user_id=user.user_id,
            topic=data.topic.strip(),
            school=data.school.strip(),
            department=data.department.strip(),
            supervisor_name=data.supervisor_name.strip(),
            status="active",
            chapters=chapters,
            created_at=now,
            updated_at=now,
        )
        self._projects[project_id] = project
        return project

    async def update_project(
        self, user: CurrentUser, project_id: str, data: ProjectUpdate
    ) -> ProjectResponse:
        project = self._require_project(user, project_id)
        updates = {
            k: v.strip() if isinstance(v, str) else v
            for k, v in data.model_dump(exclude_unset=True, mode="json").items()
        }
        updates["updated_at"] = datetime.now(UTC)
        updated = project.model_copy(update=updates)
        self._projects[project_id] = updated
        return updated.model_copy(update={"chapters": self._chapters_for_project(project_id)})

    async def list_chapters(self, user: CurrentUser, project_id: str) -> list[ChapterResponse]:
        self._require_project(user, project_id)
        return self._chapters_for_project(project_id)

    async def get_chapter(self, user: CurrentUser, chapter_id: str) -> ChapterResponse:
        return self._require_chapter(user, chapter_id)

    async def update_chapter(
        self, user: CurrentUser, chapter_id: str, data: ChapterUpdate
    ) -> ChapterResponse:
        chapter = self._require_chapter(user, chapter_id)
        updated = chapter.model_copy(
            update={"title": data.title.strip(), "updated_at": datetime.now(UTC)}
        )
        self._chapters[chapter_id] = updated
        return updated

    async def upload_chapter_version(
        self,
        user: CurrentUser,
        chapter_id: str,
        filename: str,
        file_type: FileType,
        content: bytes,
        content_hash: str,
    ) -> ChapterVersionResponse:
        chapter = self._require_chapter(user, chapter_id)
        existing_versions = [v for v in self._versions.values() if v.chapter_id == chapter_id]
        next_no = max((v.version_no for v in existing_versions), default=0) + 1
        storage_path = f"{user.user_id}/{chapter_id}/{next_no}.{file_type}"
        self._storage[storage_path] = content

        now = datetime.now(UTC)
        version = ChapterVersionResponse(
            id=str(uuid.uuid4()),
            chapter_id=chapter_id,
            version_no=next_no,
            original_filename=filename,
            file_type=file_type,
            size_bytes=len(content),
            text_hash=content_hash,
            uploaded_at=now,
        )
        self._versions[version.id] = version
        self._version_paths[version.id] = storage_path
        self._chapters[chapter_id] = chapter.model_copy(
            update={
                "status": "uploaded",
                "current_version_id": version.id,
                "updated_at": now,
            }
        )
        return version

    async def list_chapter_versions(
        self, user: CurrentUser, chapter_id: str
    ) -> list[ChapterVersionResponse]:
        self._require_chapter(user, chapter_id)
        return sorted(
            [v for v in self._versions.values() if v.chapter_id == chapter_id],
            key=lambda v: v.version_no,
            reverse=True,
        )

    async def get_version_bytes(
        self, user: CurrentUser, version_id: str
    ) -> tuple[ChapterVersionResponse, bytes]:
        version = self._versions.get(version_id)
        if version is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found.")
        self._require_chapter(user, version.chapter_id)
        path = self._version_paths[version_id]
        return version, self._storage[path]

    async def set_chapter_status(
        self, user: CurrentUser, chapter_id: str, new_status: ChapterStatus
    ) -> ChapterResponse:
        chapter = self._require_chapter(user, chapter_id)
        updated = chapter.model_copy(update={"status": new_status, "updated_at": datetime.now(UTC)})
        self._chapters[chapter_id] = updated
        return updated

    async def supersede_chapter_issues(self, user: CurrentUser, chapter_id: str) -> None:
        self._require_chapter(user, chapter_id)
        for rid, rep in list(self._reports.items()):
            if rep.chapter_id != chapter_id:
                continue
            updated_issues = [
                i.model_copy(update={"status": "superseded"}) if i.status == "open" else i
                for i in rep.issues
            ]
            self._reports[rid] = rep.model_copy(update={"issues": updated_issues})

    async def find_cached_report(
        self,
        *,
        user: CurrentUser,
        text_hash: str,
        chapter_type: ChapterType,
        prompt_version: str,
    ) -> VettingReportResponse | None:
        report_id = self._report_cache_keys.get(
            (user.user_id, text_hash, chapter_type, prompt_version)
        )
        return self._reports.get(report_id) if report_id else None

    async def clone_cached_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        cached: VettingReportResponse,
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse:
        chapter = self._require_chapter(user, chapter_id)
        version = self._versions[version_id]
        threshold = int(self._config["ready_score_threshold"])
        new_id = str(uuid.uuid4())
        cloned_issues = [
            issue.model_copy(update={"id": str(uuid.uuid4()), "report_id": new_id})
            for issue in cached.issues
        ]
        now = datetime.now(UTC)
        report = cached.model_copy(
            update={
                "id": new_id,
                "chapter_version_id": version_id,
                "chapter_id": chapter_id,
                "version_no": version.version_no,
                "ready_score_threshold": threshold,
                "issues": cloned_issues,
                "comparison": comparison,
                "cached": True,
                "created_at": now,
            }
        )
        self._reports[report.id] = report
        new_status: ChapterStatus = "ready" if report.overall_score >= threshold else "needs_fixes"
        self._chapters[chapter_id] = chapter.model_copy(
            update={
                "status": new_status,
                "marked_ready_manually": False,
                "updated_at": now,
            }
        )
        return report

    async def save_vetting_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        chapter_type: ChapterType,
        text_hash: str,
        output: VettingOutput,
        model: str,
        prompt_version: str,
        tokens_in: int,  # noqa: ARG002
        tokens_out: int,  # noqa: ARG002
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse:
        chapter = self._require_chapter(user, chapter_id)
        version = self._versions[version_id]
        threshold = int(self._config["ready_score_threshold"])
        report_id = str(uuid.uuid4())
        now = datetime.now(UTC)

        issues = [
            VettingIssueResponse(
                id=str(uuid.uuid4()),
                report_id=report_id,
                severity=item.severity,
                category=item.category,
                location_hint=item.location_hint,
                explanation=item.explanation,
                suggested_fix=item.suggested_fix,
                status="open",
            )
            for item in output.issues
        ]
        report = VettingReportResponse(
            id=report_id,
            chapter_version_id=version_id,
            chapter_id=chapter_id,
            version_no=version.version_no,
            overall_score=output.overall_score,
            ready_score_threshold=threshold,
            rubric_scores=output.rubric_scores,
            summary=output.summary,
            issues=issues,
            comparison=comparison,
            model=model,
            prompt_version=prompt_version,
            detail_level="full",
            cached=False,
            created_at=now,
        )
        self._reports[report.id] = report
        if model != "honesty-guardrail":
            self._report_cache_keys[(user.user_id, text_hash, chapter_type, prompt_version)] = (
                report.id
            )

        new_status: ChapterStatus = "ready" if output.overall_score >= threshold else "needs_fixes"
        self._chapters[chapter_id] = chapter.model_copy(
            update={
                "status": new_status,
                "marked_ready_manually": False,
                "updated_at": now,
            }
        )
        return report

    async def get_latest_report(
        self, user: CurrentUser, chapter_id: str
    ) -> VettingReportResponse | None:
        self._require_chapter(user, chapter_id)
        matching = [r for r in self._reports.values() if r.chapter_id == chapter_id]
        if not matching:
            return None
        matching.sort(key=lambda r: (r.version_no, r.created_at), reverse=True)
        return matching[0]

    async def get_version_report(
        self, user: CurrentUser, version_id: str
    ) -> VettingReportResponse | None:
        version = self._versions.get(version_id)
        if version is None:
            return None
        self._require_chapter(user, version.chapter_id)
        for report in self._reports.values():
            if report.chapter_version_id == version_id:
                return report
        return None

    async def mark_chapter_ready(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        ready: bool,
        acknowledge_below_threshold: bool,
    ) -> ChapterResponse:
        chapter = self._require_chapter(user, chapter_id)
        latest = await self.get_latest_report(user, chapter_id)
        threshold = int(self._config["ready_score_threshold"])
        if ready:
            if latest is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Upload and review this chapter before marking it ready.",
                )
            below = latest.overall_score < threshold
            if below and not acknowledge_below_threshold:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"This chapter scored {latest.overall_score}%, which is below the "
                        f"recommended {threshold}%. Confirm that you want to mark it ready anyway."
                    ),
                )
            updated = chapter.model_copy(
                update={
                    "status": "ready",
                    "marked_ready_manually": below,
                    "updated_at": datetime.now(UTC),
                }
            )
        else:
            fallback: ChapterStatus = (
                "needs_fixes" if latest and latest.overall_score < threshold else "uploaded"
            )
            updated = chapter.model_copy(
                update={
                    "status": fallback,
                    "marked_ready_manually": False,
                    "updated_at": datetime.now(UTC),
                }
            )
        self._chapters[chapter_id] = updated
        return updated

    async def list_coach_messages(
        self, user: CurrentUser, chapter_id: str
    ) -> list[CoachMessageResponse]:
        self._require_chapter(user, chapter_id)
        return list(self._coach_messages.get(chapter_id, []))

    async def add_coach_message(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapter_id: str,
        role: CoachRole,
        content: str,
        tokens: int = 0,  # noqa: ARG002
    ) -> CoachMessageResponse:
        self._require_chapter(user, chapter_id)
        msg = CoachMessageResponse(
            id=str(uuid.uuid4()),
            project_id=project_id,
            chapter_id=chapter_id,
            role=role,
            content=content,
            created_at=datetime.now(UTC),
        )
        self._coach_messages.setdefault(chapter_id, []).append(msg)
        return msg

    async def create_feedback(
        self,
        user: CurrentUser,
        page: str,
        message: str,
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "user_id": user.user_id,
            "page": page,
            "message": message,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._feedback.append(entry)
        return entry

    async def get_cached_panel_questions(
        self,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
    ) -> tuple[list[PanelQuestionItem], str, str] | None:
        return self._panel_questions.get((user.user_id, project_id, chapters_fingerprint))

    async def save_cached_panel_questions(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
        questions: list[PanelQuestionItem],
        model: str,
    ) -> str:
        now = datetime.now(UTC)
        created_at = now.isoformat()
        self._panel_questions[(user.user_id, project_id, chapters_fingerprint)] = (
            questions,
            model,
            created_at,
        )
        self._panel_question_events.setdefault(user.user_id, []).append(now)
        return created_at

    async def count_panel_question_generations_today(
        self,
        user: CurrentUser,
    ) -> int:
        today = datetime.now(UTC).date()
        events = self._panel_question_events.get(user.user_id, [])
        return sum(1 for dt in events if dt.date() == today)


class SupabaseDataStore:
    """Supabase PostgREST + Storage client.

    User-scoped operations send `Authorization: Bearer <user.access_token>` so
    Postgres Row Level Security and Storage RLS apply on every call.
    """

    def __init__(self, settings: Settings) -> None:
        self._base = settings.supabase_url.rstrip("/")
        self._anon_key = settings.supabase_anon_key
        self._service_key = settings.supabase_service_role_key
        self._bucket = settings.storage_bucket
        self._fallback_max_mb = settings.default_max_upload_mb

    def _user_headers(
        self, user: CurrentUser, extra: dict[str, str] | None = None
    ) -> dict[str, str]:
        headers = {
            "apikey": self._anon_key,
            "Authorization": f"Bearer {user.access_token}",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def _service_headers(self) -> dict[str, str]:
        key = self._service_key or self._anon_key
        headers = {
            "apikey": key,
            "Content-Type": "application/json",
        }
        # New Supabase opaque keys (sb_secret_ / sb_publishable_) are NOT JWTs and must
        # only be sent via the `apikey` header; legacy JWT keys also use Authorization Bearer.
        if key and not key.startswith(("sb_secret_", "sb_publishable_")):
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _check(self, response: httpx.Response, not_found_msg: str = "Resource not found.") -> Any:
        if response.status_code == 404:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found_msg)
        if response.status_code == 409:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This record already exists.",
            )
        if response.status_code >= 400:
            logger.error(
                "Supabase PostgREST error %s on %s %s: %s",
                response.status_code,
                response.request.method,
                response.request.url.path,
                response.text[:300],
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="We could not reach the database right now. Please try again shortly.",
            )
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    async def get_public_config(self) -> PublicConfigResponse:
        defaults = [c.model_dump() for c in DEFAULT_CHAPTERS]
        config_map: dict[str, Any] = {
            "ready_score_threshold": 75,
            "payments_enabled": False,
            "formatting_enabled": False,
            "free_period_ends_at": None,
            "max_upload_mb": self._fallback_max_mb,
            "default_chapter_titles": defaults,
        }
        if self._service_key:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self._base}/rest/v1/app_config",
                    headers=self._service_headers(),
                    params={"select": "key,value"},
                )
                if res.status_code == 200:
                    for row in res.json():
                        if row["key"] in config_map:
                            config_map[row["key"]] = row["value"]

        return PublicConfigResponse(
            ready_score_threshold=int(config_map["ready_score_threshold"]),
            payments_enabled=bool(config_map["payments_enabled"]),
            formatting_enabled=bool(config_map["formatting_enabled"]),
            free_period_ends_at=config_map["free_period_ends_at"],
            max_upload_mb=int(config_map["max_upload_mb"]),
            default_chapter_titles=[
                ChapterDefault.model_validate(item) for item in config_map["default_chapter_titles"]
            ],
        )

    async def get_profile(self, user: CurrentUser) -> ProfileResponse:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/profiles",
                headers=self._user_headers(user),
                params={"user_id": f"eq.{user.user_id}", "select": "*"},
            )
            rows = self._check(res)
            if not rows:
                # Upsert profile if the signup trigger didn't run (e.g. pre-existing auth user).
                create_res = await client.post(
                    f"{self._base}/rest/v1/profiles",
                    headers=self._user_headers(user, {"Prefer": "return=representation"}),
                    json={"user_id": user.user_id},
                )
                rows = self._check(create_res)
            row = rows[0]
            return ProfileResponse.model_validate({**row, "email": user.email})

    async def update_profile(self, user: CurrentUser, data: ProfileUpdate) -> ProfileResponse:
        await self.get_profile(user)
        updates = data.model_dump(exclude_unset=True)
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.patch(
                f"{self._base}/rest/v1/profiles",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                params={"user_id": f"eq.{user.user_id}"},
                json=updates,
            )
            if res.status_code == 409 and "username" in updates:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="That username is already taken.",
                )
            rows = self._check(res)
            return ProfileResponse.model_validate({**rows[0], "email": user.email})

    async def is_username_available(self, username: str) -> bool:
        clean = username.strip().lower()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/rpc/is_username_available",
                headers={
                    "apikey": self._anon_key,
                    "Authorization": f"Bearer {self._anon_key}",
                    "Content-Type": "application/json",
                },
                json={"p_username": clean},
            )
            result = self._check(res)
            return bool(result)

    async def resolve_login_email(self, username: str) -> str | None:
        clean = username.strip().lower()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/rpc/resolve_login_email",
                headers=self._service_headers(),
                json={"p_username": clean},
            )
            if res.status_code >= 400:
                return None
            data = res.json()
            return data if isinstance(data, str) and data.strip() else None

    async def _list_storage_paths_recursive(
        self,
        client: httpx.AsyncClient,
        user: CurrentUser,
        prefix: str,
    ) -> list[str]:
        """Recursively collect all file object keys under a user's Storage prefix."""
        found: list[str] = []
        queue: list[str] = [prefix.rstrip("/")]
        visited: set[str] = set()
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            res = await client.post(
                f"{self._base}/storage/v1/object/list/{self._bucket}",
                headers=self._user_headers(user),
                json={"prefix": f"{current}/", "limit": 1000},
            )
            if res.status_code != 200:
                continue
            entries = res.json()
            if not isinstance(entries, list):
                continue
            for entry in entries:
                name = entry.get("name")
                if not name:
                    continue
                full_path = f"{current}/{name}"
                # Supabase Storage returns id=None for virtual folder entries.
                if entry.get("id") is None:
                    queue.append(full_path)
                else:
                    found.append(full_path)
        return found

    async def delete_user_data(self, user: CurrentUser) -> None:
        async with httpx.AsyncClient(timeout=20.0) as client:
            # 1. Collect all storage paths from chapter_versions and Storage tree
            #    before cascading deletes remove the rows.
            storage_paths: set[str] = set()
            proj_res = await client.get(
                f"{self._base}/rest/v1/projects",
                headers=self._user_headers(user),
                params={"user_id": f"eq.{user.user_id}", "select": "id"},
            )
            if proj_res.status_code == 200:
                proj_ids = [r["id"] for r in proj_res.json() if r.get("id")]
                if proj_ids:
                    ch_res = await client.get(
                        f"{self._base}/rest/v1/chapters",
                        headers=self._user_headers(user),
                        params={"project_id": f"in.({','.join(proj_ids)})", "select": "id"},
                    )
                    if ch_res.status_code == 200:
                        ch_ids = [r["id"] for r in ch_res.json() if r.get("id")]
                        if ch_ids:
                            ver_res = await client.get(
                                f"{self._base}/rest/v1/chapter_versions",
                                headers=self._user_headers(user),
                                params={
                                    "chapter_id": f"in.({','.join(ch_ids)})",
                                    "select": "storage_path",
                                },
                            )
                            if ver_res.status_code == 200:
                                for row in ver_res.json():
                                    if row.get("storage_path"):
                                        storage_paths.add(row["storage_path"])

            recursive_paths = await self._list_storage_paths_recursive(client, user, user.user_id)
            storage_paths.update(recursive_paths)

            all_paths = sorted(storage_paths)
            for idx in range(0, len(all_paths), 100):
                batch = all_paths[idx : idx + 100]
                await client.request(
                    "DELETE",
                    f"{self._base}/storage/v1/object/{self._bucket}",
                    headers=self._user_headers(user),
                    json={"prefixes": batch},
                )
            # 2. Delete projects (cascades to chapters and chapter_versions) and profile.
            await client.delete(
                f"{self._base}/rest/v1/projects",
                headers=self._user_headers(user),
                params={"user_id": f"eq.{user.user_id}"},
            )
            await client.delete(
                f"{self._base}/rest/v1/profiles",
                headers=self._user_headers(user),
                params={"user_id": f"eq.{user.user_id}"},
            )
            # 3. If service role key is configured, also delete the auth.users record.
            if self._service_key:
                await client.delete(
                    f"{self._base}/auth/v1/admin/users/{user.user_id}",
                    headers=self._service_headers(),
                )

    async def get_current_project(self, user: CurrentUser) -> ProjectResponse | None:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/projects",
                headers=self._user_headers(user),
                params={
                    "user_id": f"eq.{user.user_id}",
                    "status": "eq.active",
                    "select": "*",
                    "limit": "1",
                },
            )
            rows = self._check(res)
            if not rows:
                return None
            project = ProjectResponse.model_validate(rows[0])
            chapters = await self.list_chapters(user, project.id)
            return project.model_copy(update={"chapters": chapters})

    async def create_project(self, user: CurrentUser, data: ProjectCreate) -> ProjectResponse:
        existing = await self.get_current_project(user)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active project. You can update its details instead.",
            )
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/projects",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                json={
                    "user_id": user.user_id,
                    "topic": data.topic.strip(),
                    "school": data.school.strip(),
                    "department": data.department.strip(),
                    "supervisor_name": data.supervisor_name.strip(),
                },
            )
            rows = self._check(res)
            project = ProjectResponse.model_validate(rows[0])

            titles = data.chapter_titles
            chapter_rows = [
                {
                    "project_id": project.id,
                    "number": default.number,
                    "title": (titles[idx].strip() if titles else default.title) or default.title,
                    "chapter_type": default.chapter_type,
                }
                for idx, default in enumerate(DEFAULT_CHAPTERS)
            ]
            ch_res = await client.post(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                json=chapter_rows,
            )
            chapters = [ChapterResponse.model_validate(r) for r in self._check(ch_res)]
            chapters.sort(key=lambda c: c.number)
            return project.model_copy(update={"chapters": chapters})

    async def update_project(
        self, user: CurrentUser, project_id: str, data: ProjectUpdate
    ) -> ProjectResponse:
        updates = {
            k: v.strip() if isinstance(v, str) else v
            for k, v in data.model_dump(exclude_unset=True, mode="json").items()
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.patch(
                f"{self._base}/rest/v1/projects",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                params={"id": f"eq.{project_id}"},
                json=updates,
            )
            rows = self._check(res)
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Project not found."
                )
            project = ProjectResponse.model_validate(rows[0])
            chapters = await self.list_chapters(user, project.id)
            return project.model_copy(update={"chapters": chapters})

    async def list_chapters(self, user: CurrentUser, project_id: str) -> list[ChapterResponse]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user),
                params={"project_id": f"eq.{project_id}", "select": "*", "order": "number.asc"},
            )
            rows = self._check(res)
            return [ChapterResponse.model_validate(r) for r in rows]

    async def get_chapter(self, user: CurrentUser, chapter_id: str) -> ChapterResponse:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user),
                params={"id": f"eq.{chapter_id}", "select": "*"},
            )
            rows = self._check(res)
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found."
                )
            return ChapterResponse.model_validate(rows[0])

    async def update_chapter(
        self, user: CurrentUser, chapter_id: str, data: ChapterUpdate
    ) -> ChapterResponse:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.patch(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                params={"id": f"eq.{chapter_id}"},
                json={"title": data.title.strip()},
            )
            rows = self._check(res)
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found."
                )
            return ChapterResponse.model_validate(rows[0])

    async def upload_chapter_version(
        self,
        user: CurrentUser,
        chapter_id: str,
        filename: str,
        file_type: FileType,
        content: bytes,
        content_hash: str,
    ) -> ChapterVersionResponse:
        chapter = await self.get_chapter(user, chapter_id)
        existing = await self.list_chapter_versions(user, chapter_id)
        next_no = max((v.version_no for v in existing), default=0) + 1
        ts = int(datetime.now(UTC).timestamp())
        storage_path = (
            f"{user.user_id}/{chapter.project_id}/ch{chapter.number}/"
            f"v{next_no}-{ts}-{uuid.uuid4().hex[:8]}.{file_type}"
        )
        mime = (
            "application/pdf"
            if file_type == "pdf"
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

        async with httpx.AsyncClient(timeout=30.0) as client:
            upload_res = await client.post(
                f"{self._base}/storage/v1/object/{self._bucket}/{storage_path}",
                headers={
                    "apikey": self._anon_key,
                    "Authorization": f"Bearer {user.access_token}",
                    "Content-Type": mime,
                    "x-upsert": "false",
                },
                content=content,
            )
            self._check(upload_res)

            ver_res = await client.post(
                f"{self._base}/rest/v1/chapter_versions",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                json={
                    "chapter_id": chapter_id,
                    "version_no": next_no,
                    "original_filename": filename,
                    "storage_path": storage_path,
                    "file_type": file_type,
                    "size_bytes": len(content),
                    "text_hash": content_hash,
                },
            )
            ver_rows = self._check(ver_res)
            version = ChapterVersionResponse.model_validate(ver_rows[0])

            patch_res = await client.patch(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user),
                params={"id": f"eq.{chapter_id}"},
                json={"status": "uploaded", "current_version_id": version.id},
            )
            self._check(patch_res)
            return version

    async def list_chapter_versions(
        self, user: CurrentUser, chapter_id: str
    ) -> list[ChapterVersionResponse]:
        await self.get_chapter(user, chapter_id)
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/chapter_versions",
                headers=self._user_headers(user),
                params={
                    "chapter_id": f"eq.{chapter_id}",
                    "select": "*",
                    "order": "version_no.desc",
                },
            )
            rows = self._check(res)
            return [ChapterVersionResponse.model_validate(r) for r in rows]

    async def get_version_bytes(
        self, user: CurrentUser, version_id: str
    ) -> tuple[ChapterVersionResponse, bytes]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/chapter_versions",
                headers=self._user_headers(user),
                params={"id": f"eq.{version_id}", "select": "*"},
            )
            rows = self._check(res)
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Version not found."
                )
            row = rows[0]
            version = ChapterVersionResponse.model_validate(row)
            file_res = await client.get(
                f"{self._base}/storage/v1/object/{self._bucket}/{row['storage_path']}",
                headers={
                    "apikey": self._anon_key,
                    "Authorization": f"Bearer {user.access_token}",
                },
            )
            if file_res.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Could not download the uploaded chapter file for review.",
                )
            return version, file_res.content

    async def set_chapter_status(
        self, user: CurrentUser, chapter_id: str, new_status: ChapterStatus
    ) -> ChapterResponse:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.patch(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                params={"id": f"eq.{chapter_id}"},
                json={"status": new_status},
            )
            rows = self._check(res)
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found."
                )
            return ChapterResponse.model_validate(rows[0])

    async def supersede_chapter_issues(self, user: CurrentUser, chapter_id: str) -> None:
        versions = await self.list_chapter_versions(user, chapter_id)
        if not versions:
            return
        async with httpx.AsyncClient(timeout=10.0) as client:
            for ver in versions:
                rep_res = await client.get(
                    f"{self._base}/rest/v1/vetting_reports",
                    headers=self._user_headers(user),
                    params={"chapter_version_id": f"eq.{ver.id}", "select": "id"},
                )
                if rep_res.status_code >= 400:
                    continue
                for row in rep_res.json():
                    # Best-effort: succeeds once the superseded status migration is applied.
                    await client.patch(
                        f"{self._base}/rest/v1/issues",
                        headers=self._user_headers(user),
                        params={"report_id": f"eq.{row['id']}", "status": "eq.open"},
                        json={"status": "superseded"},
                    )

    async def _hydrate_report(
        self,
        client: httpx.AsyncClient,
        user: CurrentUser,
        row: dict[str, Any],
        chapter_id: str,
        version_no: int,
        threshold: int,
        cached: bool = False,
    ) -> VettingReportResponse:
        iss_res = await client.get(
            f"{self._base}/rest/v1/issues",
            headers=self._user_headers(user),
            params={"report_id": f"eq.{row['id']}", "select": "*"},
        )
        issues = [VettingIssueResponse.model_validate(i) for i in self._check(iss_res)]
        return VettingReportResponse(
            id=row["id"],
            chapter_version_id=row["chapter_version_id"],
            chapter_id=chapter_id,
            version_no=version_no,
            overall_score=int(row["overall_score"]),
            ready_score_threshold=threshold,
            rubric_scores=[RubricScoreItem.model_validate(s) for s in row["rubric_scores"]],
            summary=row["summary"],
            issues=issues,
            comparison=(
                VersionComparison.model_validate(row["comparison"])
                if row.get("comparison")
                else None
            ),
            model=row["model"],
            prompt_version=row["prompt_version"],
            detail_level=row.get("detail_level", "full"),
            cached=cached,
            created_at=row["created_at"],
        )

    async def find_cached_report(
        self,
        *,
        user: CurrentUser,
        text_hash: str,
        chapter_type: ChapterType,
        prompt_version: str,
    ) -> VettingReportResponse | None:
        cfg = await self.get_public_config()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/vetting_reports",
                headers=self._user_headers(user),
                params={
                    "user_id": f"eq.{user.user_id}",
                    "text_hash": f"eq.{text_hash}",
                    "chapter_type": f"eq.{chapter_type}",
                    "prompt_version": f"eq.{prompt_version}",
                    "order": "created_at.desc",
                    "limit": "1",
                    "select": "*",
                },
            )
            rows = self._check(res)
            if not rows:
                return None
            return await self._hydrate_report(
                client, user, rows[0], "", 1, cfg.ready_score_threshold, cached=True
            )

    async def clone_cached_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        cached: VettingReportResponse,
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse:
        chapter = await self.get_chapter(user, chapter_id)
        output = VettingOutput(
            overall_score=cached.overall_score,
            rubric_scores=cached.rubric_scores,
            summary=cached.summary,
            issues=[
                {
                    "severity": i.severity,
                    "category": i.category,
                    "location_hint": i.location_hint,
                    "explanation": i.explanation,
                    "suggested_fix": i.suggested_fix,
                }
                for i in cached.issues
            ],
        )
        saved = await self.save_vetting_report(
            user=user,
            chapter_id=chapter_id,
            version_id=version_id,
            chapter_type=chapter.chapter_type,
            text_hash="",
            output=output,
            model=cached.model,
            prompt_version=cached.prompt_version,
            tokens_in=0,
            tokens_out=0,
            comparison=comparison,
        )
        return saved.model_copy(update={"cached": True})

    async def save_vetting_report(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        version_id: str,
        chapter_type: ChapterType,
        text_hash: str,
        output: VettingOutput,
        model: str,
        prompt_version: str,
        tokens_in: int,
        tokens_out: int,
        comparison: VersionComparison | None = None,
    ) -> VettingReportResponse:
        cfg = await self.get_public_config()
        threshold = cfg.ready_score_threshold
        async with httpx.AsyncClient(timeout=15.0) as client:
            rep_res = await client.post(
                f"{self._base}/rest/v1/vetting_reports",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                json={
                    "chapter_version_id": version_id,
                    "user_id": user.user_id,
                    "chapter_type": chapter_type,
                    "text_hash": text_hash,
                    "overall_score": output.overall_score,
                    "rubric_scores": [s.model_dump() for s in output.rubric_scores],
                    "summary": output.summary,
                    "comparison": comparison.model_dump() if comparison else None,
                    "model": model,
                    "prompt_version": prompt_version,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                },
            )
            rep_row = self._check(rep_res)[0]
            issues: list[VettingIssueResponse] = []
            if output.issues:
                iss_res = await client.post(
                    f"{self._base}/rest/v1/issues",
                    headers=self._user_headers(user, {"Prefer": "return=representation"}),
                    json=[
                        {
                            "report_id": rep_row["id"],
                            "severity": i.severity,
                            "category": i.category,
                            "location_hint": i.location_hint,
                            "explanation": i.explanation,
                            "suggested_fix": i.suggested_fix,
                        }
                        for i in output.issues
                    ],
                )
                issues = [VettingIssueResponse.model_validate(r) for r in self._check(iss_res)]

            new_status: ChapterStatus = (
                "ready" if output.overall_score >= threshold else "needs_fixes"
            )
            await client.patch(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user),
                params={"id": f"eq.{chapter_id}"},
                json={"status": new_status, "marked_ready_manually": False},
            )
            return VettingReportResponse(
                id=rep_row["id"],
                chapter_version_id=version_id,
                chapter_id=chapter_id,
                version_no=1,
                overall_score=output.overall_score,
                ready_score_threshold=threshold,
                rubric_scores=output.rubric_scores,
                summary=output.summary,
                issues=issues,
                comparison=comparison,
                model=model,
                prompt_version=prompt_version,
                detail_level="full",
                cached=False,
                created_at=rep_row["created_at"],
            )

    async def get_latest_report(
        self, user: CurrentUser, chapter_id: str
    ) -> VettingReportResponse | None:
        versions = await self.list_chapter_versions(user, chapter_id)
        for ver in versions:
            report = await self.get_version_report(user, ver.id)
            if report is not None:
                return report.model_copy(
                    update={"chapter_id": chapter_id, "version_no": ver.version_no}
                )
        return None

    async def get_version_report(
        self, user: CurrentUser, version_id: str
    ) -> VettingReportResponse | None:
        cfg = await self.get_public_config()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/vetting_reports",
                headers=self._user_headers(user),
                params={
                    "chapter_version_id": f"eq.{version_id}",
                    "order": "created_at.desc",
                    "limit": "1",
                    "select": "*",
                },
            )
            rows = self._check(res)
            if not rows:
                return None
            return await self._hydrate_report(
                client, user, rows[0], "", 1, cfg.ready_score_threshold
            )

    async def mark_chapter_ready(
        self,
        *,
        user: CurrentUser,
        chapter_id: str,
        ready: bool,
        acknowledge_below_threshold: bool,
    ) -> ChapterResponse:
        await self.get_chapter(user, chapter_id)
        latest = await self.get_latest_report(user, chapter_id)
        cfg = await self.get_public_config()
        threshold = cfg.ready_score_threshold
        if ready:
            if latest is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Upload and review this chapter before marking it ready.",
                )
            below = latest.overall_score < threshold
            if below and not acknowledge_below_threshold:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"This chapter scored {latest.overall_score}%, which is below the "
                        f"recommended {threshold}%. Confirm that you want to mark it ready anyway."
                    ),
                )
            payload: dict[str, Any] = {"status": "ready", "marked_ready_manually": below}
        else:
            fallback: ChapterStatus = (
                "needs_fixes" if latest and latest.overall_score < threshold else "uploaded"
            )
            payload = {"status": fallback, "marked_ready_manually": False}
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.patch(
                f"{self._base}/rest/v1/chapters",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                params={"id": f"eq.{chapter_id}"},
                json=payload,
            )
            return ChapterResponse.model_validate(self._check(res)[0])

    async def list_coach_messages(
        self, user: CurrentUser, chapter_id: str
    ) -> list[CoachMessageResponse]:
        await self.get_chapter(user, chapter_id)
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/coach_messages",
                headers=self._user_headers(user),
                params={
                    "chapter_id": f"eq.{chapter_id}",
                    "select": "*",
                    "order": "created_at.asc",
                },
            )
            return [CoachMessageResponse.model_validate(r) for r in self._check(res)]

    async def add_coach_message(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapter_id: str,
        role: CoachRole,
        content: str,
        tokens: int = 0,
    ) -> CoachMessageResponse:
        await self.get_chapter(user, chapter_id)
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/coach_messages",
                headers=self._user_headers(user, {"Prefer": "return=representation"}),
                json={
                    "user_id": user.user_id,
                    "project_id": project_id,
                    "chapter_id": chapter_id,
                    "role": role,
                    "content": content,
                    "tokens": tokens,
                },
            )
            return CoachMessageResponse.model_validate(self._check(res)[0])

    async def create_feedback(
        self,
        user: CurrentUser,
        page: str,
        message: str,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/feedback",
                headers=self._user_headers(user, {"Prefer": "return=minimal"}),
                json={
                    "user_id": user.user_id,
                    "page": page,
                    "message": message,
                },
            )
            if res.status_code >= 400:
                self._check(res)
            return {"status": "received"}

    async def get_cached_panel_questions(
        self,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
    ) -> tuple[list[PanelQuestionItem], str, str] | None:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/panel_questions_cache",
                headers=self._user_headers(user),
                params={
                    "project_id": f"eq.{project_id}",
                    "chapters_fingerprint": f"eq.{chapters_fingerprint}",
                    "select": "questions,model,created_at",
                    "limit": "1",
                },
            )
            if res.status_code in (400, 404):
                # Table may not be migrated yet; fail open to uncached state.
                logger.warning("panel_questions_cache lookup returned %s", res.status_code)
                return None
            rows = self._check(res)
            if not rows:
                return None
            row = rows[0]
            items = [PanelQuestionItem.model_validate(q) for q in (row.get("questions") or [])]
            return items, str(row.get("model") or ""), str(row.get("created_at") or "")

    async def save_cached_panel_questions(
        self,
        *,
        user: CurrentUser,
        project_id: str,
        chapters_fingerprint: str,
        questions: list[PanelQuestionItem],
        model: str,
    ) -> str:
        created_at = datetime.now(UTC).isoformat()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self._base}/rest/v1/panel_questions_cache",
                headers=self._user_headers(
                    user,
                    {"Prefer": "resolution=merge-duplicates,return=representation"},
                ),
                json={
                    "user_id": user.user_id,
                    "project_id": project_id,
                    "chapters_fingerprint": chapters_fingerprint,
                    "questions": [q.model_dump() for q in questions],
                    "model": model,
                },
            )
            if res.status_code in (400, 404):
                logger.warning("panel_questions_cache save skipped (status %s)", res.status_code)
                return created_at
            rows = self._check(res)
            if rows and isinstance(rows, list) and rows[0].get("created_at"):
                return str(rows[0]["created_at"])
            return created_at

    async def count_panel_question_generations_today(
        self,
        user: CurrentUser,
    ) -> int:
        start_of_day = (
            datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{self._base}/rest/v1/panel_questions_cache",
                headers=self._user_headers(user),
                params={
                    "user_id": f"eq.{user.user_id}",
                    "created_at": f"gte.{start_of_day}",
                    "select": "id",
                },
            )
            if res.status_code in (400, 404):
                return 0
            rows = self._check(res)
            return len(rows) if isinstance(rows, list) else 0


_in_memory_store = InMemoryDataStore()


def get_data_store() -> DataStore:
    settings = get_settings()
    if settings.supabase_configured and settings.environment != "test":
        return SupabaseDataStore(settings)
    return _in_memory_store


def reset_in_memory_store() -> None:
    global _in_memory_store
    _in_memory_store = InMemoryDataStore()
