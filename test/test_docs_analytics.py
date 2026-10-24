"""Static checks for the opt-in, consent-gated documentation analytics setup."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_analytics_is_not_enabled_by_a_hardcoded_measurement_id():
    config = (ROOT / "docs" / "conf.py").read_text(encoding="utf-8")
    assert 'os.getenv("GOOGLE_ANALYTICS_ID", "")' in config
    assert '"analytics_id": os.getenv' not in config
    assert "ADP_DOCS_ANALYTICS_ENABLED" in config
    assert 'or "true"' in config  # Empty GitHub Actions variables use the safe default.


def test_analytics_script_waits_for_explicit_visitor_consent():
    script = (ROOT / "docs" / "_static" / "analytics-consent.js").read_text(
        encoding="utf-8"
    )
    assert 'savedChoice === "accepted"' in script
    assert 'savedChoice === "rejected"' in script
    assert 'data-choice="accept"' in script
    assert 'data-choice="reject"' in script
    assert "googletagmanager.com/gtag/js" in script
    assert 'analytics_storage: "denied"' in script
    assert "send_page_view: true" in script
    assert "localStorage" in script


def test_docs_workflow_passes_optional_repository_variables():
    workflow = (ROOT / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    assert "vars.GOOGLE_ANALYTICS_ID" in workflow
    assert "vars.ADP_DOCS_ANALYTICS_ENABLED" in workflow
