from app.services.parsing.citation_audit import audit_citations, citation_audit_issues


def test_citation_audit_flags_missing_uncited_order_and_missing_year() -> None:
    text = """
    Solar power improves reliability (Adeyemi, 2022) and lowers costs (Musa, 2021).

    References
    Okafor, B. (2020). Off-grid solar economics.
    Adeyemi, T. (2022). Northern Nigeria microgrids.
    Bello, K. Unyearred working paper.
    """
    res = audit_citations(text)
    assert res.has_references_section is True
    assert "Musa, 2021" in res.missing_from_references
    assert "Okafor (2020)" in res.uncited_references
    assert res.out_of_order_references is True
    assert res.missing_year_references == 1

    issues = citation_audit_issues(text)
    categories = {i.category for i in issues}
    assert "Citation Audit: Missing Reference" in categories
    assert "Citation Audit: Uncited Reference" in categories
    assert "Citation Audit: Missing Year" in categories
    assert "Citation Audit: Alphabetical Order" in categories


def test_citation_audit_clean_references_produces_no_issues() -> None:
    text = """
    Microgrids reduce outages (Adeyemi, 2022; Okafor, 2023).

    References
    Adeyemi, T. (2022). Northern Nigeria microgrids.
    Okafor, B. (2023). Community solar tariffs.
    """
    assert citation_audit_issues(text) == []
