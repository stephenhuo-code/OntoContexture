"""T039：MCP 请求头提供器为发往 AI 网关的连接附加委托令牌（research R6，E4）。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from contexture_omnigent import mcp_headers
from contexture_omnigent.mcp_headers import DelegatedHeaders, SessionExpired

from contexture_core.token_exchange import SyncTokenExchanger

GATEWAY = "http://ai-gateway.example.svc:8080"
SUBJECT_URL = "http://bff.example.svc:8081/bff/internal/v1/agent-subject-token"
TOKEN_URL = "https://idp.example.com/realms/test/protocol/openid-connect/token"


@dataclass
class Cfg:
    url: str | None


class World:
    def __init__(self) -> None:
        self.subject_status = 200
        self.exchange_status = 200
        self.subject_calls: list[str] = []
        self.exchange_calls: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == SUBJECT_URL:
            self.subject_calls.append(request.headers.get("authorization", ""))
            if self.subject_status != 200:
                return httpx.Response(
                    self.subject_status,
                    json={"code": "auth.session_expired", "message": "", "trace_id": ""},
                )
            return httpx.Response(
                200, json={"subject_token": f"subject-{len(self.subject_calls)}", "expires_in": 300}
            )
        assert str(request.url) == TOKEN_URL
        form = dict(httpx.QueryParams(request.content.decode()))
        self.exchange_calls.append(form)
        if self.exchange_status != 200:
            return httpx.Response(self.exchange_status, json={"error": "invalid_grant"})
        return httpx.Response(
            200, json={"access_token": f"gw-{form['subject_token']}", "expires_in": 300}
        )


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
def headers(world: World) -> DelegatedHeaders:
    http = httpx.Client(transport=httpx.MockTransport(world.handler))
    return DelegatedHeaders(
        gateway_url=GATEWAY,
        subject_token_url=SUBJECT_URL,
        exchanger=SyncTokenExchanger(
            token_url=TOKEN_URL, client_id="contexture-agent-default", client_secret="s", http=http
        ),
        runner_token=lambda: "runner-token",
        http=http,
    )


def test_non_gateway_server_untouched(headers: DelegatedHeaders, world: World) -> None:
    assert headers(Cfg(url="http://other.example.com/mcp")) is None
    assert headers(Cfg(url=GATEWAY + "evil.example.com/mcp")) is None
    assert headers(Cfg(url=None)) is None
    assert headers(object()) is None
    assert world.subject_calls == []


def test_gateway_gets_delegated_token(headers: DelegatedHeaders, world: World) -> None:
    result = headers(Cfg(url=GATEWAY + "/mcp"))
    assert result == {"Authorization": "Bearer gw-subject-1"}
    assert world.subject_calls == ["Bearer runner-token"]
    form = world.exchange_calls[0]
    assert form["audience"] == "contexture-ai-gateway"
    assert form["client_id"] == "contexture-agent-default"
    assert form["subject_token"] == "subject-1"


def test_cached_until_expiry(headers: DelegatedHeaders, world: World) -> None:
    headers(Cfg(url=GATEWAY + "/mcp"))
    headers(Cfg(url=GATEWAY + "/om-mcp"))
    assert len(world.subject_calls) == 1
    assert len(world.exchange_calls) == 1


def test_subject_expiry_respected(
    world: World, headers: DelegatedHeaders, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [1000.0]
    monkeypatch.setattr(mcp_headers.time, "monotonic", lambda: now[0])
    headers(Cfg(url=GATEWAY + "/mcp"))
    now[0] += 400
    headers(Cfg(url=GATEWAY + "/mcp"))
    assert len(world.subject_calls) == 2


def test_subject_401_raises_session_expired_and_clears(
    headers: DelegatedHeaders, world: World
) -> None:
    headers(Cfg(url=GATEWAY + "/mcp"))
    world.subject_status = 401
    headers.invalidate()
    with pytest.raises(SessionExpired) as info:
        headers(Cfg(url=GATEWAY + "/mcp"))
    assert info.value.code == "auth.session_expired"
    world.subject_status = 200
    headers(Cfg(url=GATEWAY + "/mcp"))
    assert len(world.subject_calls) == 3


def test_exchange_rejected_clears_and_raises(headers: DelegatedHeaders, world: World) -> None:
    world.exchange_status = 400
    with pytest.raises(SessionExpired):
        headers(Cfg(url=GATEWAY + "/mcp"))
    world.exchange_status = 200
    assert headers(Cfg(url=GATEWAY + "/mcp")) == {"Authorization": "Bearer gw-subject-2"}


def test_missing_runner_token(world: World) -> None:
    http = httpx.Client(transport=httpx.MockTransport(world.handler))
    h = DelegatedHeaders(
        gateway_url=GATEWAY,
        subject_token_url=SUBJECT_URL,
        exchanger=SyncTokenExchanger(
            token_url=TOKEN_URL, client_id="c", client_secret="s", http=http
        ),
        runner_token=lambda: None,
        http=http,
    )
    with pytest.raises(SessionExpired):
        h(Cfg(url=GATEWAY + "/mcp"))


def test_tokens_not_logged(
    headers: DelegatedHeaders, world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    headers(Cfg(url=GATEWAY + "/mcp"))
    world.subject_status = 401
    headers.invalidate()
    with pytest.raises(SessionExpired):
        headers(Cfg(url=GATEWAY + "/mcp"))
    text = caplog.text
    for secret in ("runner-token", "subject-1", "gw-subject-1"):
        assert secret not in text


def test_module_provider_disabled_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CTX_GATEWAY_URL", raising=False)
    monkeypatch.setattr(mcp_headers, "_instance", None)
    assert mcp_headers.provider(Cfg(url=GATEWAY + "/mcp")) is None


def test_module_provider_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    built: list[Any] = []
    for k, v in {
        "CTX_GATEWAY_URL": GATEWAY,
        "CTX_SUBJECT_TOKEN_URL": SUBJECT_URL,
        "CTX_TOKEN_URL": TOKEN_URL,
        "CTX_AGENT_CLIENT_ID": "contexture-agent-default",
        "CTX_AGENT_CLIENT_SECRET": "s",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(mcp_headers, "_instance", None)
    monkeypatch.setattr(
        DelegatedHeaders, "__call__", lambda self, cfg: built.append(self) or {"X": "1"}
    )
    assert mcp_headers.provider(Cfg(url=GATEWAY + "/mcp")) == {"X": "1"}
    assert mcp_headers.provider(Cfg(url=GATEWAY + "/mcp")) == {"X": "1"}
    assert built[0] is built[1]
    assert built[0].gateway_url == GATEWAY
