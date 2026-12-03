"""T026：服务端能力拦截按共享策略放行 / 拒绝（contracts/omnigent-proxy.md §3）。"""

from __future__ import annotations

import json
import time
from typing import Any

import jwt
import pytest
from contexture_omnigent.auth import RUNNER_ISSUER
from contexture_omnigent.guard import Guard

from contexture_core.agent_policy import AgentPolicy

AGENT_ID = "f" * 32
POLICY = AgentPolicy.load()


class Downstream:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bytes]] = []

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        body = b""
        if scope["type"] == "http":
            message = await receive()
            body = message.get("body", b"")
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})
        else:
            await send({"type": "websocket.accept"})
        self.calls.append((scope["path"], body))


async def call(guard: Guard, scope: dict[str, Any], body: bytes = b"") -> list[dict[str, Any]]:
    sent: list[dict[str, Any]] = []
    chunks = [{"type": "http.request", "body": body, "more_body": False}]

    async def receive() -> dict[str, Any]:
        return chunks.pop(0) if chunks else {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await guard(scope, receive, send)
    return sent


def status(sent: list[dict[str, Any]]) -> int | str:
    first = sent[0]
    if first["type"] == "websocket.close":
        return f"ws-close-{first['code']}"
    if first["type"] == "websocket.accept":
        return "ws-accept"
    return int(first["status"])


@pytest.fixture
def app() -> Downstream:
    return Downstream()


@pytest.fixture
def guard(app: Downstream) -> Guard:
    return Guard(app, POLICY, agent_ids=[AGENT_ID])


def runner_token() -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": RUNNER_ISSUER, "aud": RUNNER_ISSUER, "sub": "u", "iat": now, "exp": now + 60},
        "x" * 32,
    )


def user_headers() -> dict[str, str]:
    return {"authorization": "Bearer user.token.value"}


@pytest.mark.parametrize("case", POLICY.deny_examples, ids=lambda c: f"{c['method']} {c['path']}")
async def test_deny_examples(guard: Guard, scope_factory: Any, case: dict[str, str]) -> None:
    kind = "websocket" if case["method"] == "WS" else "http"
    sent = await call(
        guard, scope_factory(case["path"], method=case["method"], headers=user_headers(), kind=kind)
    )
    if kind == "websocket":
        assert status(sent) == "ws-close-4403"
    else:
        assert status(sent) == 403
        body = json.loads(sent[1]["body"])
        assert body["code"] == "agent.capability_not_enabled"
        assert body["details"]["reason"] == "path_not_allowed"


async def test_unknown_new_route_denied(guard: Guard, scope_factory: Any) -> None:
    sent = await call(guard, scope_factory("/v1/brand-new-feature", headers=user_headers()))
    assert status(sent) == 403


@pytest.mark.parametrize(
    ("method", "path", "kind"),
    [
        ("GET", "/v1/info", "http"),
        ("GET", "/v1/sessions/s1/items", "http"),
        ("GET", "/v1/sessions/s1/stream", "http"),
        ("PUT", "/v1/sessions/s1/read-state", "http"),
        ("WS", "/v1/sessions/updates", "websocket"),
    ],
)
async def test_user_allowed(
    guard: Guard, app: Downstream, scope_factory: Any, method: str, path: str, kind: str
) -> None:
    sent = await call(guard, scope_factory(path, method=method, headers=user_headers(), kind=kind))
    assert status(sent) in (200, "ws-accept")
    assert app.calls[-1][0] == path


async def test_runner_binding_callbacks_pass(guard: Guard, scope_factory: Any) -> None:
    assert (
        status(await call(guard, scope_factory("/v1/runners/r1/tunnel", kind="websocket")))
        == "ws-accept"
    )
    assert status(await call(guard, scope_factory("/v1/runners/r1/token", method="POST"))) == 200
    assert (
        status(
            await call(
                guard, scope_factory("/v1/sessions/s1/hooks/permission-request", method="POST")
            )
        )
        == 200
    )


async def test_host_token_callbacks(guard: Guard, scope_factory: Any) -> None:
    host = {"x-omnigent-host-token": "boot-token"}
    assert (
        status(
            await call(guard, scope_factory("/v1/hosts/h1/tunnel", headers=host, kind="websocket"))
        )
        == "ws-accept"
    )
    assert (
        status(await call(guard, scope_factory("/v1/hosts/h1/credentials/github", headers=host)))
        == 200
    )
    assert status(await call(guard, scope_factory("/v1/me", headers=host))) == 200
    # 主机令牌不能打开其他主机接口；没有主机令牌时主机回调也被拒绝
    assert status(await call(guard, scope_factory("/v1/hosts/h1/filesystem", headers=host))) == 403
    assert (
        status(
            await call(
                guard,
                scope_factory("/v1/hosts/h1/tunnel", headers=user_headers(), kind="websocket"),
            )
        )
        == "ws-close-4403"
    )


async def test_runner_token_paths(guard: Guard, scope_factory: Any) -> None:
    headers = {"authorization": f"Bearer {runner_token()}"}
    for method, path in [
        ("POST", "/v1/sessions/s1/mcp"),
        ("GET", "/v1/sessions/s1/agent/contents"),
        ("POST", "/v1/sessions/s1/policies/evaluate"),
        ("PATCH", "/v1/sessions/s1"),
    ]:
        assert (
            status(await call(guard, scope_factory(path, method=method, headers=headers), b"{}"))
            == 200
        ), path
    # runner 事件不受用户事件类型限制
    assert (
        status(
            await call(
                guard,
                scope_factory("/v1/sessions/s1/events", method="POST", headers=headers),
                b'{"type":"x"}',
            )
        )
        == 200
    )
    # 清单外的路径即使带 runner 令牌也拒绝
    assert status(await call(guard, scope_factory("/v1/scheduled-tasks", headers=headers))) == 403


async def test_user_cannot_call_session_mcp(guard: Guard, scope_factory: Any) -> None:
    sent = await call(
        guard, scope_factory("/v1/sessions/s1/mcp", method="POST", headers=user_headers()), b"{}"
    )
    assert status(sent) == 403


async def test_session_create_body(guard: Guard, app: Downstream, scope_factory: Any) -> None:
    scope = scope_factory("/v1/sessions", method="POST", headers=user_headers())
    ok = json.dumps({"agent_id": AGENT_ID, "host_type": "managed", "title": "t"}).encode()
    assert status(await call(guard, dict(scope), ok)) == 200
    assert app.calls[-1] == ("/v1/sessions", ok)  # 请求体原样转发
    for bad, reason in [
        ({"agent_id": "0" * 32, "host_type": "managed"}, "agent_not_allowed"),
        ({"agent_id": AGENT_ID, "host_type": "local"}, "host_type_not_allowed"),
        (
            {"agent_id": AGENT_ID, "host_type": "managed", "host_id": "h1"},
            "field_not_allowed:host_id",
        ),
        (
            {"agent_id": AGENT_ID, "host_type": "managed", "workspaces": ["/"]},
            "field_not_allowed:workspaces",
        ),
    ]:
        sent = await call(guard, dict(scope), json.dumps(bad).encode())
        assert status(sent) == 403
        assert json.loads(sent[1]["body"])["details"]["reason"] == reason


async def test_events_body(guard: Guard, scope_factory: Any) -> None:
    scope = scope_factory("/v1/sessions/s1/events", method="POST", headers=user_headers())
    assert status(await call(guard, dict(scope), b'{"type":"message","data":{"text":"hi"}}')) == 200
    assert status(await call(guard, dict(scope), b'{"type":"interrupt"}')) == 200
    assert status(await call(guard, dict(scope), b'{"type":"terminal_input"}')) == 403
    assert status(await call(guard, dict(scope), b'{"type":"message","tools":["shell"]}')) == 403


async def test_session_patch_body(guard: Guard, scope_factory: Any) -> None:
    scope = scope_factory("/v1/sessions/s1", method="PATCH", headers=user_headers())
    assert status(await call(guard, dict(scope), b'{"title":"x"}')) == 200
    assert status(await call(guard, dict(scope), b'{"owner":"u2"}')) == 403


async def test_base_path_prefix(guard: Guard, scope_factory: Any) -> None:
    scope = scope_factory("/omnigent/v1/info", headers=user_headers())
    scope["root_path"] = "/omnigent"
    assert status(await call(guard, scope)) == 200
    scope = scope_factory("/omnigent/v1/hosts", headers=user_headers())
    scope["root_path"] = "/omnigent"
    assert status(await call(guard, scope)) == 403


async def test_lifespan_passthrough(guard: Guard, app: Downstream) -> None:
    seen: list[str] = []

    async def inner(scope: dict[str, Any], receive: Any, send: Any) -> None:
        seen.append(scope["type"])

    await Guard(inner, POLICY, agent_ids=[])({"type": "lifespan"}, None, None)  # type: ignore[arg-type]
    assert seen == ["lifespan"]


def test_from_env(monkeypatch: pytest.MonkeyPatch, app: Downstream) -> None:
    monkeypatch.delenv("CTX_AGENT_POLICY", raising=False)
    g = Guard.from_env(app, resolve_agent_id=lambda name: f"id-{name}")
    assert g.agent_ids == frozenset({"id-genius"})
