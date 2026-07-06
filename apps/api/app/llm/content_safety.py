import httpx

from app.config import settings

BLOCKED_CATEGORIES = {"Hate", "SelfHarm", "Sexual", "Violence"}


async def analyze_text_safety(text: str) -> tuple[bool, str | None]:
    if not settings.azure_content_safety_enabled:
        return _unavailable_result("content_safety_disabled")

    if not settings.azure_content_safety_configured:
        return _unavailable_result("content_safety_unconfigured")

    url = (
        f"{settings.azure_content_safety_endpoint.rstrip('/')}"
        "/contentsafety/text:analyze"
        "?api-version=2024-09-01"
    )
    payload = {"text": text, "categories": sorted(BLOCKED_CATEGORIES)}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                headers={
                    "Ocp-Apim-Subscription-Key": settings.azure_content_safety_api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPError:
        return _unavailable_result("content_safety_unavailable")

    for analysis in body.get("categoriesAnalysis", []):
        if analysis.get("category") in BLOCKED_CATEGORIES and analysis.get("severity", 0) >= 2:
            return False, analysis.get("category")

    return True, None


def _unavailable_result(category: str) -> tuple[bool, str | None]:
    if settings.content_safety_required:
        return False, category
    return True, None


async def check_content_safety() -> tuple[bool, str]:
    if not settings.chat_abstain_on_content_safety:
        return True, "content_safety_not_used"
    if not settings.azure_content_safety_enabled:
        if settings.content_safety_required:
            return False, "content_safety_disabled_required"
        return True, "content_safety_disabled_degraded"
    if not settings.azure_content_safety_configured:
        if settings.content_safety_required:
            return False, "content_safety_unconfigured_required"
        return True, "content_safety_unconfigured_degraded"
    return True, "ok"
