"""T024：KeycloakAuthProvider 只从签名令牌识别用户（contracts/omnigent-proxy.md §1、§6）。"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import jwt
import pytest
from contexture_omnigent.auth import RUNNER_ISSUER, KeycloakAuthProvider
from starlette.requests import HTTPConnection
from tests.conftest import AUDIENCE, ISSUER, JWKS_URL, RUNNER_SECRET, Idp


@pytest.fixture
def provider(idp: Idp) -> KeycloakAuthProvider:
    return KeycloakAuthProvider(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        audience=AUDIENCE,
        runner_secret=RUNNER_SECRET,
        http=idp.http(),
    )


def conn(
    scope_factory: Callable[..., dict[str, Any]],
    token: str | None,
    kind: str = "http",
    **headers: str,
) -> HTTPConnection:
    if token is not None:
        headers["authorization"] = f"Bearer {token}"
    return HTTPConnection(scope_factory("/v1/me", headers=headers, kind=kind))


@pytest.mark.parametrize("kind", ["http", "websocket"])
def test_valid_keycloak_token_returns_sub(
    provider: KeycloakAuthProvider, idp: Idp, scope_factory: Any, kind: str
) -> None:
    assert provider.get_user_id(conn(scope_factory, idp.token(sub="u-42"), kind=kind)) == "u-42"


def test_audience_list_containing_omnigent_is_accepted(
    provider: KeycloakAuthProvider, idp: Idp, scope_factory: Any
) -> None:
    token = idp.token(aud=["contexture-bff", AUDIENCE])
    assert provider.get_user_id(conn(scope_factory, token)) == "user-1"


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "contexture-bff"},  # 受众不是 contexture-omnigent
        {"exp": int(time.time()) - 3600},  # 已过期
        {"iss": "https://evil.example.com/realms/test"},
        {"sub": None},
    ],
)
def test_rejected_keycloak_tokens(
    provider: KeycloakAuthProvider, idp: Idp, scope_factory: Any, overrides: dict[str, Any]
) -> None:
    assert provider.get_user_id(conn(scope_factory, idp.token(**overrides))) is None


def test_bad_signature_rejected(provider: KeycloakAuthProvider, scope_factory: Any) -> None:
    other = Idp()  # 同 kid、不同密钥
    assert provider.get_user_id(conn(scope_factory, other.token())) is None


def test_no_token_or_garbage(provider: KeycloakAuthProvider, scope_factory: Any) -> None:
    assert provider.get_user_id(conn(scope_factory, None)) is None
    assert provider.get_user_id(conn(scope_factory, "not-a-jwt")) is None
    basic = HTTPConnection(scope_factory("/v1/me", headers={"authorization": "Basic dXNlcjpwYXNz"}))
    assert provider.get_user_id(basic) is None


def test_identity_headers_are_ignored(provider: KeycloakAuthProvider, scope_factory: Any) -> None:
    c = conn(
        scope_factory,
        None,
        **{
            "x-forwarded-email": "admin@example.com",
            "x-forwarded-user": "admin",
            "x-auth-request-user": "admin",
        },
    )
    assert provider.get_user_id(c) is None


def test_runner_token_roundtrip(provider: KeycloakAuthProvider, scope_factory: Any) -> None:
    token = provider.mint_runner_token("owner-7", 600)
    assert token is not None
    claims = jwt.decode(
        token, RUNNER_SECRET, algorithms=["HS256"], audience=RUNNER_ISSUER, issuer=RUNNER_ISSUER
    )
    assert claims["sub"] == "owner-7"
    assert claims["exp"] - claims["iat"] == 600
    assert provider.get_user_id(conn(scope_factory, token)) == "owner-7"


def test_runner_token_wrong_secret_or_expired(
    provider: KeycloakAuthProvider, scope_factory: Any
) -> None:
    now = int(time.time())
    base = {"sub": "u", "iss": RUNNER_ISSUER, "aud": RUNNER_ISSUER, "iat": now, "exp": now + 60}
    forged = jwt.encode(base, "another-secret-another-secret-0000", algorithm="HS256")
    expired = jwt.encode({**base, "exp": now - 120}, RUNNER_SECRET, algorithm="HS256")
    wrong_aud = jwt.encode({**base, "aud": "contexture-omnigent"}, RUNNER_SECRET, algorithm="HS256")
    for token in (forged, expired, wrong_aud):
        assert provider.get_user_id(conn(scope_factory, token)) is None


def test_no_algorithm_mixing(provider: KeycloakAuthProvider, idp: Idp, scope_factory: Any) -> None:
    now = int(time.time())
    # Keycloak 签发者 + HS256（用 runner 密钥）不得被接受
    hs_keycloak = jwt.encode(
        {"iss": ISSUER, "aud": AUDIENCE, "sub": "u", "jti": "j", "iat": now, "exp": now + 60},
        RUNNER_SECRET,
        algorithm="HS256",
        headers={"kid": idp.kid},
    )
    assert provider.get_user_id(conn(scope_factory, hs_keycloak)) is None
    # runner 签发者 + RS256（用 Keycloak 私钥）不得被接受
    rs_runner = jwt.encode(
        {"iss": RUNNER_ISSUER, "aud": RUNNER_ISSUER, "sub": "u", "iat": now, "exp": now + 60},
        idp.key,
        algorithm="RS256",
        headers={"kid": idp.kid},
    )
    assert provider.get_user_id(conn(scope_factory, rs_runner)) is None


def test_from_env_requires_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CTX_KEYCLOAK_ISSUER", raising=False)
    monkeypatch.delenv("CTX_RUNNER_TOKEN_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        KeycloakAuthProvider.from_env()
    monkeypatch.setenv("CTX_KEYCLOAK_ISSUER", ISSUER)
    monkeypatch.setenv("CTX_RUNNER_TOKEN_SECRET", "short")
    with pytest.raises(RuntimeError):
        KeycloakAuthProvider.from_env()
    monkeypatch.setenv("CTX_RUNNER_TOKEN_SECRET", RUNNER_SECRET)
    p = KeycloakAuthProvider.from_env()
    assert p.audience == AUDIENCE
    assert p.jwks_url == JWKS_URL
