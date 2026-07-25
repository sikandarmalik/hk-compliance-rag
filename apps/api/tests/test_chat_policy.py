from app.chat.policy import resolve_retrieval_policy


def test_retrieval_policy_allows_unrestricted_public_corpus_without_persona_or_scope():
    policy = resolve_retrieval_policy(persona=None, requested_issuers=None)

    assert policy.allowed_issuers is None
    assert policy.reason == "unrestricted_public_corpus"
    assert not policy.access_denied


def test_retrieval_policy_normalizes_request_scope_without_persona():
    policy = resolve_retrieval_policy(
        persona=None,
        requested_issuers=[" hkma ", "SFC", "hkma"],
    )

    assert policy.allowed_issuers == ["HKMA", "SFC"]
    assert policy.reason == "request_scope"


def test_retrieval_policy_applies_known_persona_scope():
    policy = resolve_retrieval_policy(persona="hkma_reviewer", requested_issuers=None)

    assert policy.persona == "hkma_reviewer"
    assert policy.persona_allowed_issuers == ["HKMA"]
    assert policy.allowed_issuers == ["HKMA"]
    assert policy.reason == "persona_scope"


def test_retrieval_policy_intersects_request_scope_with_persona_scope():
    policy = resolve_retrieval_policy(
        persona="compliance",
        requested_issuers=["SFC", "UNKNOWN", "HKMA"],
    )

    assert policy.persona_allowed_issuers == ["HKMA", "SFC"]
    assert policy.requested_issuers == ["SFC", "UNKNOWN", "HKMA"]
    assert policy.allowed_issuers == ["SFC", "HKMA"]
    assert policy.reason == "scope_intersection"


def test_retrieval_policy_denies_unknown_persona():
    policy = resolve_retrieval_policy(persona="contractor", requested_issuers=["HKMA"])

    assert policy.allowed_issuers == []
    assert policy.reason == "unknown_persona"
    assert policy.access_denied


def test_retrieval_policy_denies_empty_scope_intersection():
    policy = resolve_retrieval_policy(persona="hkma_reviewer", requested_issuers=["SFC"])

    assert policy.allowed_issuers == []
    assert policy.reason == "empty_scope_intersection"
    assert policy.access_denied
