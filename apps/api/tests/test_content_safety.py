from unittest.mock import patch

from app.llm.content_safety import analyze_text_safety, check_content_safety


async def test_content_safety_allows_degraded_development_when_unconfigured():
    with patch("app.llm.content_safety.settings") as settings:
        settings.azure_content_safety_enabled = True
        settings.azure_content_safety_configured = False
        settings.content_safety_required = False
        safe, category = await analyze_text_safety("hello")

    assert safe is True
    assert category is None


async def test_content_safety_fails_closed_when_required_and_unconfigured():
    with patch("app.llm.content_safety.settings") as settings:
        settings.azure_content_safety_enabled = True
        settings.azure_content_safety_configured = False
        settings.content_safety_required = True
        safe, category = await analyze_text_safety("hello")

    assert safe is False
    assert category == "content_safety_unconfigured"


async def test_content_safety_readiness_reports_required_missing_config():
    with patch("app.llm.content_safety.settings") as settings:
        settings.chat_abstain_on_content_safety = True
        settings.azure_content_safety_enabled = True
        settings.azure_content_safety_configured = False
        settings.content_safety_required = True
        ok, detail = await check_content_safety()

    assert ok is False
    assert detail == "content_safety_unconfigured_required"
