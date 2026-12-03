"""MCP 请求头提供器（入口点组 ``omnigent.mcp_header_providers``）。

扩展缝隙为最小补丁，见 third_party/omnigent/PATCHES.md。

在 runner 中为发往 AI 网关的 MCP 连接附加委托令牌（research R6，E4 实测）：
1. 以 runner 的服务端令牌（Omnigent 为会话所有者签发）向 BFF 换取该用户的主体令牌，
   BFF 经 Omnigent ``/v1/me`` 核验；
2. 以 Agent 自己的 Keycloak 客户端做标准令牌交换，得到受众为 ``contexture-ai-gateway`` 的令牌
   （sub = 人，azp = Agent）。
令牌只在内存中缓存到过期前，不写磁盘、不写日志。
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

import httpx

from contexture_core.errors import ContextureError, InvalidToken
from contexture_core.token_exchange import SyncTokenExchanger

GATEWAY_AUDIENCE = "contexture-ai-gateway"
SKEW_SECONDS = 30

log = logging.getLogger(__name__)


class SessionExpired(RuntimeError):
    """织境登录已过期或委托身份不可用：用户须重新登录（错误码 auth.session_expired）。"""

    code = "auth.session_expired"

    def __init__(self, message: str = "织境登录已过期，请重新登录后再试") -> None:
        super().__init__(message)


def runner_server_token() -> str | None:
    """runner 访问 Omnigent server 用的令牌。

    v0.24.0 没有公开接口，使用 runner 内部的令牌工厂（私有，升级 Omnigent 时须回归，见 README）。
    """
    from omnigent.runner._entry import _make_auth_token_factory

    factory = _make_auth_token_factory()
    return factory() if factory else None


class DelegatedHeaders:
    def __init__(
        self,
        *,
        gateway_url: str,
        subject_token_url: str,
        exchanger: SyncTokenExchanger,
        runner_token: Callable[[], str | None],
        http: httpx.Client,
        audience: str = GATEWAY_AUDIENCE,
    ) -> None:
        self.gateway_url = gateway_url.rstrip("/")
        self.subject_token_url = subject_token_url
        self.exchanger = exchanger
        self.runner_token = runner_token
        self.http = http
        self.audience = audience
        self._subject: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def __call__(self, config: Any) -> Mapping[str, str] | None:
        url = str(getattr(config, "url", None) or "")
        if not (url == self.gateway_url or url.startswith(self.gateway_url + "/")):
            return None
        runner = self.runner_token()
        if not runner:
            log.warning("runner 没有服务端令牌，无法取得委托身份")
            raise SessionExpired()
        subject = self._subject_token(runner)
        try:
            token = self.exchanger.exchange(subject, self.audience)
        except InvalidToken as exc:
            log.info("委托令牌交换被拒绝，清除缓存")
            self.exchanger.forget(subject)
            self.invalidate()
            raise SessionExpired() from exc
        return {"Authorization": f"Bearer {token}"}

    def invalidate(self) -> None:
        with self._lock:
            self._subject.clear()

    def _subject_token(self, runner: str) -> str:
        key = hashlib.sha256(runner.encode()).hexdigest()
        with self._lock:
            cached = self._subject.get(key)
            if cached and cached[1] > time.monotonic():
                return cached[0]
        try:
            resp = self.http.post(
                self.subject_token_url, headers={"Authorization": f"Bearer {runner}"}
            )
        except httpx.HTTPError as exc:
            raise ContextureError(
                "upstream.unavailable", "织境服务暂时不可用", status_code=502
            ) from exc
        if resp.status_code in (401, 403):
            log.info("主体令牌接口拒绝（%s），用户须重新登录", resp.status_code)
            self.invalidate()
            raise SessionExpired()
        if resp.status_code != 200:
            raise ContextureError("upstream.unavailable", "织境服务暂时不可用", status_code=502)
        body = resp.json()
        subject = str(body["subject_token"])
        ttl = float(body.get("expires_in", 60)) - SKEW_SECONDS
        with self._lock:
            self._subject[key] = (subject, time.monotonic() + max(ttl, 0))
        return subject


_instance: DelegatedHeaders | None = None
_instance_lock = threading.Lock()


def _build_from_env() -> DelegatedHeaders | None:
    gateway = os.environ.get("CTX_GATEWAY_MCP_URL", "").strip()
    if not gateway:
        return None
    http = httpx.Client(timeout=10)
    return DelegatedHeaders(
        gateway_url=gateway,
        subject_token_url=os.environ["CTX_SUBJECT_TOKEN_URL"],
        exchanger=SyncTokenExchanger(
            token_url=os.environ["CTX_TOKEN_URL"],
            client_id=os.environ["CTX_AGENT_CLIENT_ID"],
            client_secret=os.environ["CTX_AGENT_CLIENT_SECRET"],
            http=http,
        ),
        runner_token=runner_server_token,
        http=http,
    )


def provider(config: Any) -> Mapping[str, str] | None:
    """入口点：未配置网关地址（如 server 进程）时不附加任何头。"""
    global _instance
    with _instance_lock:
        if _instance is None:
            _instance = _build_from_env()
        instance = _instance
    return instance(config) if instance is not None else None
