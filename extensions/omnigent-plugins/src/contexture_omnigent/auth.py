"""Omnigent 用户识别：只信 Keycloak 签名令牌与本服务签发的 runner 令牌。

契约见 contracts/omnigent-proxy.md §1、§6。

官方扩展点 ``AuthProvider``：``get_user_id`` 从 ``Authorization: Bearer`` 识别用户，忽略一切身份头；
``mint_runner_token`` 为托管 runner 的回调签发短期令牌（E3 实测：不实现时 runner 回调全部 401）。
按未验证的 ``iss`` 选择校验方式，Keycloak 令牌只接受非对称算法，runner 令牌只接受 HS256，不混用。
"""

from __future__ import annotations

import logging
import os
import time

import httpx
import jwt
from omnigent.server.auth import AuthProvider
from starlette.requests import HTTPConnection

from contexture_core.auth import TokenVerifier
from contexture_core.errors import ContextureError

RUNNER_ISSUER = "contexture-omnigent-runner"
DEFAULT_AUDIENCE = "contexture-omnigent"
MIN_SECRET_LENGTH = 32

log = logging.getLogger(__name__)


def bearer_from_headers(conn: HTTPConnection) -> str | None:
    header = conn.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def unverified_issuer(token: str) -> str | None:
    try:
        issuer = jwt.decode(token, options={"verify_signature": False}).get("iss")
    except jwt.PyJWTError:
        return None
    return issuer if isinstance(issuer, str) else None


class KeycloakAuthProvider(AuthProvider):
    def __init__(
        self,
        *,
        issuer: str,
        jwks_url: str,
        audience: str,
        runner_secret: str,
        http: httpx.Client | None = None,
    ) -> None:
        if len(runner_secret) < MIN_SECRET_LENGTH:
            raise RuntimeError(f"runner 令牌密钥至少 {MIN_SECRET_LENGTH} 个字符")
        self.issuer = issuer
        self.jwks_url = jwks_url
        self.audience = audience
        self._runner_secret = runner_secret
        self._verifier = TokenVerifier(
            jwks_url=jwks_url, issuer=issuer, audience=audience, http=http
        )

    @classmethod
    def from_env(cls) -> KeycloakAuthProvider:
        issuer = os.environ.get("CTX_KEYCLOAK_ISSUER", "").strip()
        secret = os.environ.get("CTX_RUNNER_TOKEN_SECRET", "")
        if not issuer or not secret:
            raise RuntimeError("缺少 CTX_KEYCLOAK_ISSUER 或 CTX_RUNNER_TOKEN_SECRET")
        return cls(
            issuer=issuer,
            jwks_url=os.environ.get("CTX_KEYCLOAK_JWKS")
            or f"{issuer}/protocol/openid-connect/certs",
            audience=os.environ.get("CTX_OMNIGENT_AUDIENCE") or DEFAULT_AUDIENCE,
            runner_secret=secret,
        )

    def get_user_id(self, request: HTTPConnection) -> str | None:
        token = bearer_from_headers(request)
        if token is None:
            return None
        if unverified_issuer(token) == RUNNER_ISSUER:
            return self._runner_subject(token)
        try:
            claims = self._verifier.verify(token)
        except ContextureError as exc:
            log.info("用户令牌被拒绝：%s", exc.code)
            return None
        return str(claims["sub"])

    def _runner_subject(self, token: str) -> str | None:
        try:
            claims = jwt.decode(
                token,
                self._runner_secret,
                algorithms=["HS256"],
                audience=RUNNER_ISSUER,
                issuer=RUNNER_ISSUER,
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.PyJWTError as exc:
            log.info("runner 令牌被拒绝：%s", type(exc).__name__)
            return None
        subject = claims.get("sub")
        return subject if isinstance(subject, str) and subject else None

    def mint_runner_token(self, user_id: str, ttl_seconds: int) -> str | None:
        now = int(time.time())
        claims = {
            "sub": user_id,
            "iss": RUNNER_ISSUER,
            "aud": RUNNER_ISSUER,
            "iat": now,
            "exp": now + ttl_seconds,
        }
        return jwt.encode(claims, self._runner_secret, algorithm="HS256")
