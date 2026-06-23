from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.dependencies import readiness_checks

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready() -> JSONResponse:
    checks = await readiness_checks()
    all_ok = all(check["ok"] for check in checks.values())
    body = {
        "status": "ready" if all_ok else "not_ready",
        "checks": checks,
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=body,
    )
