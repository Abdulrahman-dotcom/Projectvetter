"""Dr. AI Coach service: contextual to the student's chapter and latest vetting report.

Guardrails:
- Never ghostwrites a full chapter or whole sections.
- Never invents citations or research data.
- Keeps conversation history bounded to control LLM token cost.
"""

import re

from app.llm.base import ChatMessage, LLMClient, LLMTextResult
from app.schemas.coach import CoachMessageResponse
from app.schemas.project import ChapterResponse, ProjectResponse
from app.schemas.vetting import VettingReportResponse

MAX_HISTORY_MESSAGES = 12

_GHOSTWRITE_RE = re.compile(
    r"\b(?:write|rewrite|generate|draft)\s+(?:my\s+|the\s+|this\s+)?(?:whole|entire|full)?\s*"
    r"(?:chapter|literature\s+review|methodology|introduction|project)\b",
    re.IGNORECASE,
)


def is_ghostwriting_request(message: str) -> bool:
    return bool(_GHOSTWRITE_RE.search(message))


def ghostwriting_refusal(chapter_title: str) -> str:
    return (
        f"I can't write or rewrite your whole {chapter_title} chapter for you — your project "
        "needs to stay in your own voice so you can defend it confidently before your supervisor. "
        "Instead, I can help you plan an outline, explain any issue from your report, or give "
        "feedback on 1–2 sentences you've drafted. Which issue would you like to tackle first?"
    )


def build_suggested_prompts(report: VettingReportResponse | None) -> list[str]:
    if report is None:
        return [
            "What should this chapter include before I upload my first draft?",
            "How should I structure my subsections?",
        ]
    prompts: list[str] = []
    if report.issues:
        top = report.issues[0]
        prompts.append(f"Explain how to fix: {top.category}")
    prompts.append("Give me a quick checklist before I re-upload")
    prompts.append("How can I strengthen my citations in this chapter?")
    return prompts[:3]


def build_coach_system_prompt(
    *,
    project: ProjectResponse,
    chapter: ChapterResponse,
    report: VettingReportResponse | None,
) -> str:
    report_block = "No vetting report yet for this chapter."
    if report is not None:
        issue_lines = "\n".join(
            f"- [{i.severity.upper()}] {i.category} ({i.location_hint or 'general'}): "
            f"{i.explanation} | Fix: {i.suggested_fix}"
            for i in report.issues[:10]
        )
        report_block = (
            f"Latest score: {report.overall_score}% (recommended Ready threshold: "
            f"{report.ready_score_threshold}%)\n"
            f"Summary: {report.summary}\n"
            f"Open issues:\n{issue_lines or '(none)'}"
        )

    return (
        "You are Dr. AI, a calm, encouraging academic coach helping a Nigerian final-year "
        "student improve their project chapter before submitting it to their supervisor.\n\n"
        f"Project topic: {project.topic}\n"
        f"Department: {project.department}\n"
        f"Chapter {chapter.number}: {chapter.title} (status: {chapter.status})\n\n"
        f"{report_block}\n\n"
        "Coaching rules:\n"
        "1. Be practical, concise, and encouraging. Plain English.\n"
        "2. NEVER write or rewrite a whole chapter or full section for the student.\n"
        "3. NEVER invent citations, authors, or statistics.\n"
        "4. You may give at most 1-2 short example sentences to illustrate a fix.\n"
    )


async def generate_coach_reply(
    *,
    llm: LLMClient,
    project: ProjectResponse,
    chapter: ChapterResponse,
    report: VettingReportResponse | None,
    history: list[CoachMessageResponse],
    user_message: str,
) -> LLMTextResult:
    if is_ghostwriting_request(user_message):
        return LLMTextResult(
            text=ghostwriting_refusal(chapter.title),
            model="coach-guardrail",
            tokens_in=0,
            tokens_out=0,
        )

    system_prompt = build_coach_system_prompt(
        project=project,
        chapter=chapter,
        report=report,
    )
    trimmed = history[-MAX_HISTORY_MESSAGES:]
    messages = [ChatMessage(role=m.role, content=m.content) for m in trimmed]
    messages.append(ChatMessage(role="user", content=user_message))
    return await llm.generate_text(
        system_prompt=system_prompt,
        messages=messages,
        max_output_tokens=800,
    )
