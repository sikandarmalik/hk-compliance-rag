from dataclasses import dataclass

_PERSONA_ISSUER_SCOPES: dict[str, list[str]] = {
    "compliance": ["HKMA", "SFC"],
    "compliance_generalist": ["HKMA", "SFC"],
    "hkma": ["HKMA"],
    "hkma_reviewer": ["HKMA"],
    "sfc": ["SFC"],
    "sfc_reviewer": ["SFC"],
}


@dataclass(frozen=True)
class RetrievalPolicy:
    persona: str | None
    requested_issuers: list[str] | None
    persona_allowed_issuers: list[str] | None
    allowed_issuers: list[str] | None
    reason: str

    @property
    def access_denied(self) -> bool:
        return self.allowed_issuers == []

    def audit_metadata(self) -> dict:
        return {
            "persona": self.persona,
            "requested_allowed_issuers": self.requested_issuers,
            "persona_allowed_issuers": self.persona_allowed_issuers,
            "resolved_allowed_issuers": self.allowed_issuers,
            "reason": self.reason,
        }


def resolve_retrieval_policy(
    *,
    persona: str | None,
    requested_issuers: list[str] | None,
) -> RetrievalPolicy:
    normalized_persona = _normalize_persona(persona)
    normalized_request = _normalize_issuers(requested_issuers)

    if normalized_persona is None:
        reason = "request_scope" if normalized_request is not None else "unrestricted_public_corpus"
        return RetrievalPolicy(
            persona=None,
            requested_issuers=normalized_request,
            persona_allowed_issuers=None,
            allowed_issuers=normalized_request,
            reason=reason,
        )

    persona_scope = _PERSONA_ISSUER_SCOPES.get(normalized_persona)
    if persona_scope is None:
        return RetrievalPolicy(
            persona=normalized_persona,
            requested_issuers=normalized_request,
            persona_allowed_issuers=[],
            allowed_issuers=[],
            reason="unknown_persona",
        )

    if normalized_request is None:
        return RetrievalPolicy(
            persona=normalized_persona,
            requested_issuers=None,
            persona_allowed_issuers=persona_scope,
            allowed_issuers=persona_scope,
            reason="persona_scope",
        )

    resolved = [issuer for issuer in normalized_request if issuer in persona_scope]
    return RetrievalPolicy(
        persona=normalized_persona,
        requested_issuers=normalized_request,
        persona_allowed_issuers=persona_scope,
        allowed_issuers=resolved,
        reason="scope_intersection" if resolved else "empty_scope_intersection",
    )


def _normalize_persona(persona: str | None) -> str | None:
    if persona is None:
        return None
    normalized = persona.strip().lower()
    return normalized or None


def _normalize_issuers(issuers: list[str] | None) -> list[str] | None:
    if issuers is None:
        return None

    normalized: list[str] = []
    seen: set[str] = set()
    for issuer in issuers:
        value = issuer.strip().upper()
        if value and value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized
