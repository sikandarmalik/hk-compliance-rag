from app.search.client import _build_issuer_filter


def test_build_issuer_filter_normalizes_and_escapes_values():
    assert _build_issuer_filter(["hkma", "SFC"]) == "issuer eq 'HKMA' or issuer eq 'SFC'"
    assert _build_issuer_filter(["O'BRIEN"]) == "issuer eq 'O''BRIEN'"


def test_build_issuer_filter_handles_unrestricted_and_empty_scopes():
    assert _build_issuer_filter(None) is None
    assert _build_issuer_filter([]) == "issuer eq '__NO_ALLOWED_ISSUERS__'"
