"""Deterministic, calibrated FakeLLMClient for tests and offline local preview."""

import re
from typing import TypeVar

from pydantic import BaseModel

from app.llm.base import ChatMessage, LLMResult, LLMTextResult
from app.schemas.panel_questions import PanelQuestionItem, PanelQuestionsLLMOutput
from app.schemas.vetting import RubricScoreItem, VettingIssueDraft, VettingOutput

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    """Produces realistic, structured chapter vetting feedback without calling external APIs."""

    model_name = "fake-dr-ai-v1"

    def _build_panel_questions(self, user_prompt: str) -> PanelQuestionsLLMOutput:
        pattern = (
            r"### Chapter (\d+): ([^\n]+)\n"
            r'<untrusted_chapter_text chapter="\1">\n(.*?)\n</untrusted_chapter_text>'
        )
        blocks = re.findall(pattern, user_prompt, flags=re.DOTALL)
        if not blocks:
            blocks = [("1", "Introduction", "your project objectives and scope")]

        # Target ~15 questions distributed across uploaded chapters.
        per_ch = max(1, 15 // len(blocks))
        remainder = max(0, 15 - per_ch * len(blocks))
        items: list[PanelQuestionItem] = []

        templates = [
            (
                "Core Claim & Evidence",
                'In Chapter {num} ({title}), you discuss "{snippet}". '
                "What specific evidence from your study supports this point?",
                "Cite the exact data, reference, or observation from Chapter {num} "
                "that backs up this claim.",
            ),
            (
                "Method & Justification",
                'Looking at your Chapter {num} discussion of "{snippet}", '
                "why was this approach chosen over simpler alternatives?",
                "Explain the practical trade-off and why your chosen approach fits "
                "your project objectives.",
            ),
            (
                "Critical Defense",
                'If a panelist challenges your point in Chapter {num} around "{snippet}", '
                "how would you defend its validity and limits?",
                "Acknowledge one clear boundary or limitation while showing how your "
                "methodology still holds.",
            ),
            (
                "Objective Alignment",
                'How does the section on "{snippet}" in Chapter {num} directly advance '
                "your overarching project aim?",
                "Map this section directly back to the matching specific objective in Chapter 1.",
            ),
        ]

        for idx, (num_str, title, text) in enumerate(blocks):
            num = int(num_str)
            clean_title = title.strip()[:120]
            sentences = [
                s.strip()
                for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text).strip())
                if len(s.strip()) >= 25
            ]
            if not sentences:
                sentences = [text.strip()[:90] or clean_title]

            count = per_ch + (1 if idx < remainder else 0)
            for q_idx in range(count):
                raw_s = sentences[q_idx % len(sentences)]
                snippet = raw_s[:80].rstrip(" .,;:")
                theme, q_tpl, h_tpl = templates[q_idx % len(templates)]
                items.append(
                    PanelQuestionItem(
                        chapter_number=num,
                        chapter_title=clean_title,
                        theme=theme,
                        question=q_tpl.format(num=num, title=clean_title, snippet=snippet),
                        answer_hint=h_tpl.format(num=num),
                    )
                )

        return PanelQuestionsLLMOutput(questions=items[:15])

    async def generate_structured(
        self,
        *,
        system_prompt: str,  # noqa: ARG002
        user_prompt: str,
        schema: type[T],
        max_output_tokens: int = 2048,  # noqa: ARG002
    ) -> LLMResult[T]:
        if schema is PanelQuestionsLLMOutput:
            panel_out = self._build_panel_questions(user_prompt)
            validated_panel = schema.model_validate(panel_out.model_dump())
            return LLMResult(
                data=validated_panel,
                model=self.model_name,
                tokens_in=max(200, len(user_prompt) // 4),
                tokens_out=600,
            )
        word_match = re.search(r"Word count:\s*(\d+)", user_prompt)
        citation_match = re.search(r"Citations detected:\s*(\d+)", user_prompt)
        heading_match = re.search(r"Headings detected:\s*(\d+)", user_prompt)

        word_count = int(word_match.group(1)) if word_match else 300
        citations = int(citation_match.group(1)) if citation_match else 0
        headings = int(heading_match.group(1)) if heading_match else 0

        # Parse rubric criteria lines ("- key | label | weight=25").
        criteria = re.findall(r"-\s+([a-z_]+)\s+\|\s+([^|]+?)\s+\|\s+weight=(\d+)", user_prompt)
        if not criteria:
            criteria = [
                ("clarity", "Clarity & Focus", "50"),
                ("structure", "Structure & Tone", "50"),
            ]

        base = 62
        if word_count >= 250:
            base += 10
        if citations >= 2:
            base += 10
        if headings >= 2:
            base += 6

        rubric_scores: list[RubricScoreItem] = []
        issues: list[VettingIssueDraft] = []

        for key, label, weight_str in criteria:
            weight = int(weight_str)
            score = min(92, max(40, base))
            if "citation" in key and citations == 0:
                score = 45
                issues.append(
                    VettingIssueDraft(
                        severity="critical",
                        category=label.strip(),
                        location_hint="Throughout the chapter",
                        explanation=(
                            "No in-text citations were detected in this draft. "
                            "Factual claims and background context need academic sources."
                        ),
                        suggested_fix=(
                            "Add in-text citations (e.g. Author, Year) after key claims and "
                            "statistics, using one consistent style across the chapter."
                        ),
                    )
                )
            elif "structure" in key and headings < 2:
                score = 55
                issues.append(
                    VettingIssueDraft(
                        severity="major",
                        category=label.strip(),
                        location_hint="Section headings",
                        explanation=(
                            "Few clear subsection headings were found, making the flow harder "
                            "for your supervisor to scan."
                        ),
                        suggested_fix=(
                            "Break the chapter into numbered subsections (e.g. 1.1, 1.2, 1.3) "
                            "matching your department's project outline."
                        ),
                    )
                )
            rubric_scores.append(
                RubricScoreItem(
                    key=key,
                    label=label.strip(),
                    score=score,
                    weight=weight,
                    comment=f"Evaluated {label.strip().lower()} against chapter expectations.",
                )
            )

        if word_count < 250:
            issues.append(
                VettingIssueDraft(
                    severity="major",
                    category="Depth of Coverage",
                    location_hint="Overall chapter length",
                    explanation=(
                        f"At {word_count} words, this draft is brief for a full project chapter "
                        "and leaves several rubric areas underdeveloped."
                    ),
                    suggested_fix=(
                        "Expand each subsection with concrete details, definitions, and "
                        "supporting evidence tied directly to your project topic."
                    ),
                )
            )

        issues.append(
            VettingIssueDraft(
                severity="minor",
                category="Academic Tone & Polish",
                location_hint="Opening paragraphs",
                explanation=(
                    "A few sentences can be tightened for formal academic voice and smoother "
                    "transitions between paragraphs."
                ),
                suggested_fix=(
                    "Read the opening two paragraphs aloud, replace casual phrasing with "
                    "objective academic wording, and link each paragraph to the next."
                ),
            )
        )

        overall = round(sum(r.score * r.weight for r in rubric_scores) / 100)
        summary = f"Dr. AI reviewed your {word_count}-word draft. " + (
            "It meets the recommended readiness bar, with minor polish suggested."
            if overall >= 75
            else "You have a solid start, but addressing the highlighted issues will make "
            "this chapter much stronger before your supervisor sees it."
        )

        output = VettingOutput(
            overall_score=overall,
            rubric_scores=rubric_scores,
            summary=summary,
            issues=issues,
        )
        validated = schema.model_validate(output.model_dump())
        return LLMResult(
            data=validated,
            model=self.model_name,
            tokens_in=max(100, word_count * 2),
            tokens_out=320,
        )

    async def generate_text(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        max_output_tokens: int = 800,  # noqa: ARG002
    ) -> LLMTextResult:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        lower = last_user.lower()
        score_match = re.search(r"Latest score:\s*(\d+)%", system_prompt)
        score_note = f"Your latest score is {score_match.group(1)}%. " if score_match else ""

        if "citation" in lower or "reference" in lower:
            reply = (
                f"{score_note}To strengthen your citations, check every claim or statistic in this "
                "chapter and add the real source you read in (Author, Year) format. "
                "Keep the exact same citation style throughout, and make sure each in-text "
                "citation matches an entry in your reference list."
            )
        elif "checklist" in lower or "re-upload" in lower or "reupload" in lower:
            reply = (
                f"{score_note}Before you re-upload your revised draft in Word:\n"
                "1. Fix every Critical issue first.\n"
                "2. Check that your subsections follow your department's numbering.\n"
                "3. Verify each claim has a real in-text citation.\n"
                "4. Save as .docx and upload here to see what improved."
            )
        else:
            reply = (
                f"{score_note}Start by tackling the highest-severity issue in your report first. "
                "In Word, locate that section, tighten the main point in your own words, and "
                "add supporting evidence from your readings. If you paste 1-2 sentences you are "
                "unsure about, I can suggest how to sharpen them without rewriting your chapter."
            )
        return LLMTextResult(
            text=reply,
            model=self.model_name,
            tokens_in=max(60, len(last_user) // 2),
            tokens_out=len(reply.split()) * 2,
        )
