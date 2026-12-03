"""标准令牌交换（RFC 8693）。

独立于 MCP SDK：Omnigent 扩展（extensions/omnigent-plugins）运行在 mcp 1.x 环境中，
也复用本模块（007）。
"""

import hashlib
import time

import httpx

from contexture_core import telemetry
from contexture_core.errors import InvalidToken, UpstreamUnavailable

TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"  # noqa: S105
ACCESS_TOKEN_TYPE = "urn:ietf:params:oauth:token-type:access_token"  # noqa: S105


class _ExchangeCache:
    """令牌交换的公共部分：请求表单、按（主体令牌摘要、受众）缓存到过期前 ``skew_seconds``。"""

    def __init__(
        self, *, token_url: str, client_id: str, client_secret: str, skew_seconds: int
    ) -> None:
        self.token_url = token_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.skew = skew_seconds
        self._cache: dict[tuple[str, str], tuple[str, float]] = {}

    def _form(self, subject_token: str, audience: str) -> dict[str, str]:
        return {
            "grant_type": TOKEN_EXCHANGE,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "subject_token": subject_token,
            "subject_token_type": ACCESS_TOKEN_TYPE,
            "audience": audience,
        }

    def _lookup(self, subject_token: str, audience: str) -> tuple[tuple[str, str], str | None]:
        key = (hashlib.sha256(subject_token.encode()).hexdigest(), audience)
        cached = self._cache.get(key)
        return key, cached[0] if cached and cached[1] > time.monotonic() else None

    def _store(self, key: tuple[str, str], resp: httpx.Response) -> str:
        if resp.status_code >= 500:
            raise UpstreamUnavailable("Keycloak 不可用", details={"upstream": "keycloak"})
        if resp.status_code != 200:
            raise InvalidToken("令牌交换被拒绝")
        body = resp.json()
        token = str(body["access_token"])
        ttl = float(body.get("expires_in", 60)) - self.skew
        now = time.monotonic()
        self._cache[key] = (token, now + max(ttl, 0))
        self._evict(now)
        return token

    def forget(self, subject_token: str) -> None:
        """丢弃某个主体令牌的全部缓存（主体令牌失效时调用）。"""
        digest = hashlib.sha256(subject_token.encode()).hexdigest()
        self._cache = {k: v for k, v in self._cache.items() if k[0] != digest}

    def _evict(self, now: float) -> None:
        if len(self._cache) > 10_000:
            self._cache = {k: v for k, v in self._cache.items() if v[1] > now}


class TokenExchanger(_ExchangeCache):
    """标准令牌交换（RFC 8693，异步）。"""

    def __init__(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        http: httpx.AsyncClient | None = None,
        skew_seconds: int = 30,
    ) -> None:
        super().__init__(
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            skew_seconds=skew_seconds,
        )
        self.http = http or telemetry.traced_client(timeout=10)

    async def exchange(self, subject_token: str, audience: str) -> str:
        key, cached = self._lookup(subject_token, audience)
        if cached is not None:
            return cached
        try:
            resp = await self.http.post(self.token_url, data=self._form(subject_token, audience))
        except httpx.HTTPError as exc:
            raise UpstreamUnavailable("Keycloak 不可用", details={"upstream": "keycloak"}) from exc
        return self._store(key, resp)


class SyncTokenExchanger(_ExchangeCache):
    """同步版本：供只能同步调用的扩展点使用（如 Omnigent 的 MCP 请求头提供器）。"""

    def __init__(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        http: httpx.Client | None = None,
        skew_seconds: int = 30,
    ) -> None:
        super().__init__(
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            skew_seconds=skew_seconds,
        )
        self.http = http or httpx.Client(timeout=10)

    def exchange(self, subject_token: str, audience: str) -> str:
        key, cached = self._lookup(subject_token, audience)
        if cached is not None:
            return cached
        try:
            resp = self.http.post(self.token_url, data=self._form(subject_token, audience))
        except httpx.HTTPError as exc:
            raise UpstreamUnavailable("Keycloak 不可用", details={"upstream": "keycloak"}) from exc
        return self._store(key, resp)
