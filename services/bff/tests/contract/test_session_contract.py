from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient


def test_browser_failure_has_safe_redirect_contract(signed_client: TestClient) -> None:
    response = signed_client.get(
        "/bff/v1/auth/callback",
        params={"code": "SECRET", "state": "forged", "error_description": "PRIVATE"},
    )
    assert response.status_code == 303
    location = urlparse(response.headers["location"])
    assert location.path == "/auth/error"
    assert not location.netloc
    query = parse_qs(location.query)
    assert query["reason"] == ["invalid_response"]
    assert query["return_to"] == ["/home"]
    assert set(query) <= {"reason", "return_to", "trace_id"}
    assert "SECRET" not in response.text + response.headers["location"]
    assert "PRIVATE" not in response.text + response.headers["location"]
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize(
    "path",
    ["/bff/v1/me", "/bff/v1/object-types/equipment", "/bff/v1/object-types/equipment/objects"],
)
def test_json_auth_failure_is_not_a_browser_redirect(signed_client: TestClient, path: str) -> None:
    response = signed_client.get(path)
    assert response.status_code == 401
    assert "location" not in response.headers
    assert set(response.json()) >= {"code", "message", "trace_id"}


def test_local_logout_contract_is_empty_and_idempotent(signed_client: TestClient) -> None:
    response = signed_client.post("/bff/v1/auth/logout")
    assert response.status_code == 204
    assert response.content == b""
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]


def test_login_failure_reason_enum_includes_not_member() -> None:
    """044 FR-009：签名令牌中没有本部署组织时以 reason=not_member 跳转（contracts/changes.md）。"""
    import re

    from contract_helpers import SPEC

    pattern = SPEC["components"]["responses"]["LoginFailure"]["headers"]["Location"]["schema"][
        "pattern"
    ]
    assert pattern == (
        r"^/auth/error\?reason=(cancelled|invalid_response|unavailable|internal|not_member)(&|$)"
    )
    assert re.match(pattern, "/auth/error?reason=not_member&trace_id=" + "a" * 32)
    for existing in ("cancelled", "invalid_response", "unavailable", "internal"):
        assert re.match(pattern, f"/auth/error?reason={existing}")


def test_bff_contract_version_at_least_0_4_0() -> None:
    """044 先于 042 合入：044 升到 0.4.0，之后只升不降（主协调会话 2026-12-17）。"""
    from contract_helpers import SPEC

    major, minor, patch = (int(x) for x in SPEC["info"]["version"].split("."))
    assert (major, minor, patch) >= (0, 4, 0)
