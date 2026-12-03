"""公共夹具：本地生成 RSA 密钥并以 MockTransport 提供 JWKS，签发 Keycloak 风格的令牌。"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "https://idp.example.com/realms/test"
JWKS_URL = f"{ISSUER}/protocol/openid-connect/certs"
AUDIENCE = "contexture-omnigent"
RUNNER_SECRET = "runner-secret-for-tests-0123456789abcdef"


class Idp:
    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = "k1"
        self.jwks_calls = 0

    def jwks(self) -> dict[str, Any]:
        public = json.loads(RSAAlgorithm.to_jwk(self.key.public_key()))
        public.update({"kid": self.kid, "use": "sig", "alg": "RS256"})
        return {"keys": [public]}

    def http(self) -> httpx.Client:
        def handler(request: httpx.Request) -> httpx.Response:
            assert str(request.url) == JWKS_URL
            self.jwks_calls += 1
            return httpx.Response(200, json=self.jwks())

        return httpx.Client(transport=httpx.MockTransport(handler))

    def token(self, **overrides: Any) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "user-1",
            "jti": str(uuid.uuid4()),
            "iat": now,
            "exp": now + 300,
            "azp": "contexture-bff",
        }
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": self.kid})


@pytest.fixture
def idp() -> Idp:
    return Idp()


@pytest.fixture
def scope_factory() -> Callable[..., dict[str, Any]]:
    def make(
        path: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        kind: str = "http",
    ) -> dict[str, Any]:
        raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
        scope: dict[str, Any] = {"type": kind, "path": path, "headers": raw, "query_string": b""}
        if kind == "http":
            scope["method"] = method
        return scope

    return make
