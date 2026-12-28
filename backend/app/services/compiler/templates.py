"""Configurable formatting templates for full-project compilation.

All spacing, margin, font, and numbering defaults live here in one place.
Students are reminded to check their department's guideline before binding.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CompileTemplate:
    id: str
    label: str
    description: str
    font_name: str = "Times New Roman"
    font_size_pt: int = 12
    line_spacing: float = 1.5
    margin_left_in: float = 1.5
    margin_right_in: float = 1.0
    margin_top_in: float = 1.0
    margin_bottom_in: float = 1.0
    front_matter_numbering: str = "lowerRoman"
    body_numbering: str = "decimal"
    page_number_position: str = "bottom-center"
    note: str = "Check your department's guideline before final submission."


COMPILE_TEMPLATES: dict[str, CompileTemplate] = {
    "academic_1_5": CompileTemplate(
        id="academic_1_5",
        label="Standard Academic (1.5 spacing)",
        description=(
            "Times New Roman 12pt, 1.5 line spacing, 1.5\" left margin & 1\" other margins, "
            "justified body, Roman front matter (i, ii, iii) & Arabic chapters (1, 2, 3)."
        ),
        line_spacing=1.5,
    ),
    "academic_2_0": CompileTemplate(
        id="academic_2_0",
        label="Double-Spaced Academic (2.0 spacing)",
        description=(
            "Times New Roman 12pt, 2.0 line spacing, 1.5\" left margin & 1\" other margins, "
            "justified body, Roman front matter (i, ii, iii) & Arabic chapters (1, 2, 3)."
        ),
        line_spacing=2.0,
    ),
}


def get_compile_template(template_id: str | None) -> CompileTemplate:
    if template_id and template_id in COMPILE_TEMPLATES:
        return COMPILE_TEMPLATES[template_id]
    return COMPILE_TEMPLATES["academic_1_5"]
