from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.chat.errors import ChatError
from app.chat.service import answer_question
from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/v1/chat", tags=["chat"])

_STATUS_MAP = {
    "embed_api_key_missing": status.HTTP_503_SERVICE_UNAVAILABLE,
    "chat_api_key_missing": status.HTTP_503_SERVICE_UNAVAILABLE,
    "embed_rate_limit": status.HTTP_429_TOO_MANY_REQUESTS,
    "chat_rate_limit": status.HTTP_429_TOO_MANY_REQUESTS,
    "embed_api_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "chat_api_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "search_not_configured": status.HTTP_503_SERVICE_UNAVAILABLE,
}


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    x_persona: str | None = Header(default=None, alias="X-Persona"),
    x_allowed_issuers: str | None = Header(default=None, alias="X-Allowed-Issuers"),
    session: AsyncSession = Depends(get_db),
) -> ChatResponse:
    if x_persona and request.persona is None:
        request.persona = x_persona
    if x_allowed_issuers and request.allowed_issuers is None:
        request.allowed_issuers = [
            issuer.strip()
            for issuer in x_allowed_issuers.split(",")
            if issuer.strip()
        ]
    try:
        return await answer_question(session=session, request=request)
    except ChatError as exc:
        raise HTTPException(
            status_code=_STATUS_MAP.get(exc.code, status.HTTP_502_BAD_GATEWAY),
            detail=exc.code,
        ) from exc
