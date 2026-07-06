from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embed import EmbedScheduleError, schedule_document_embed

_STATUS_MAP = {
    "document_not_found": status.HTTP_404_NOT_FOUND,
    "document_not_embeddible": status.HTTP_409_CONFLICT,
    "document_already_embedded": status.HTTP_409_CONFLICT,
    "embed_api_key_missing": status.HTTP_503_SERVICE_UNAVAILABLE,
    "search_not_configured": status.HTTP_503_SERVICE_UNAVAILABLE,
}


async def trigger_document_embed(session: AsyncSession, document_id: UUID) -> str:
    try:
        await schedule_document_embed(session, document_id)
    except EmbedScheduleError as exc:
        raise HTTPException(
            status_code=_STATUS_MAP.get(exc.code, status.HTTP_400_BAD_REQUEST),
            detail=exc.code,
        ) from exc
    return "queued"
