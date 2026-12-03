"""T057：嵌入工作台的 Omnigent 代理。

策略：contracts/agent/omnigent-proxy-policy.yaml；说明：omnigent-proxy.md §1–§3。
"""

import json
from typing import Any

import httpx
import pytest
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeOidc, FakeSessions, user_context
from fastapi.testclient import TestClient
from omnigent_fake import AGENT_ID, FakeExchanger
from starlette.websockets import WebSocketDisconnect

from contexture_bff.adapters.omnigent import OmnigentClient
from contexture_bff.api.deps import current_context
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings
from contexture_core.agent_policy import AgentPolicy

PREFIX = "/bff/v1/agent/omnigent"
POLICY = AgentPolicy.load()


class Upstream:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/v1/agents":
            body = {
                "data": [{"id": AGENT_ID, "name": "genius"}, {"id": "p", "name": "polly"}],
                "has_more": False,
            }
            return httpx.Response(200, json=body)
        if request.url.path.endswith("/stream"):
            return httpx.Response(
                200, headers={"content-type": "text/event-stream"}, content=b"data: {}\n\n"
            )
        return httpx.Response(
            200,
            json={"ok": True, "path": request.url.path},
            headers={"set-cookie": "x=1", "x-upstream": "1"},
        )

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]


class FakeSocket:
    """代替上游 WebSocket：记录建立连接时的路径与请求头，回显收到的消息。"""

    def __init__(self) -> None:
        self.opened: list[tuple[str, dict[str, str]]] = []

    def connect(self, path: str, query: str, headers: dict[str, str]) -> "FakeConnection":
        self.opened.append((f"{path}?{query}" if query else path, headers))
        return FakeConnection()


class FakeConnection:
    def __init__(self) -> None:
        self.queue: list[str] = ['{"type":"hello"}']

    async def __aenter__(self) -> "FakeConnection":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def send(self, message: str | bytes) -> None:
        self.queue.append(f"echo:{message!s}")

    async def recv(self) -> str:
        import asyncio

        while not self.queue:
            await asyncio.sleep(0.01)
        return self.queue.pop(0)

    async def close(self) -> None:
        return None


@pytest.fixture
def upstream() -> Upstream:
    return Upstream()


@pytest.fixture
def sockets() -> FakeSocket:
    return FakeSocket()


def build(upstream: Upstream, sockets: FakeSocket, *, user: bool = True) -> TestClient:
    http = httpx.AsyncClient(transport=httpx.MockTransport(upstream.handler))
    omni = OmnigentClient(
        base_url="http://omnigent.test",
        exchanger=FakeExchanger(),
        audience="contexture-omnigent",
        agent_name="genius",
        http=http,
    )
    omni.connect_ws = sockets.connect  # type: ignore[method-assign]
    app = create_app(
        BffSettings(tenant_id="local", public_url="http://testserver"),
        services=Services(
            sessions=FakeSessions(),
            oidc=FakeOidc(),
            object_types=FakeObjectTypes(),
            object_data=FakeObjectData(),
            authenticator=None,
            omnigent=omni,
        ),
    )
    if user:
        app.dependency_overrides[current_context] = lambda: user_context(token="user-access")
    return TestClient(app)


@pytest.fixture
def client(upstream: Upstream, sockets: FakeSocket) -> TestClient:
    return build(upstream, sockets)


@pytest.mark.parametrize("case", POLICY.deny_examples, ids=lambda c: f"{c['method']} {c['path']}")
def test_deny_examples(client: TestClient, upstream: Upstream, case: dict[str, str]) -> None:
    if case["method"] == "WS":
        with (
            pytest.raises(WebSocketDisconnect) as info,
            client.websocket_connect(PREFIX + case["path"]) as ws,
        ):
            ws.receive_text()
        assert info.value.code == 4403
        return
    r = client.request(case["method"], PREFIX + case["path"], json={})
    assert (r.status_code, r.json()["code"]) == (403, "agent.capability_not_enabled")
    assert upstream.requests == []


def test_unlisted_route_denied(client: TestClient, upstream: Upstream) -> None:
    assert client.get(f"{PREFIX}/v1/brand-new").status_code == 403
    assert client.delete(f"{PREFIX}/v1/sessions/s1").status_code in (403, 405)
    assert upstream.requests == []


def test_allowed_request_gets_exchanged_token_and_stripped_headers(
    client: TestClient, upstream: Upstream
) -> None:
    r = client.get(
        f"{PREFIX}/v1/sessions/s1/items?limit=5",
        headers={
            "Authorization": "Bearer browser-token",
            "X-Forwarded-Email": "admin@example.com",
            "X-Omnigent-Host-Token": "boot",
            "X-Auth-Request-User": "admin",
            "Accept": "application/json",
        },
    )
    assert r.status_code == 200 and r.json()["path"] == "/v1/sessions/s1/items"
    sent = upstream.last
    assert sent.url.params["limit"] == "5"
    assert sent.headers["authorization"] == "Bearer omni:user-access"
    for h in ("x-forwarded-email", "x-omnigent-host-token", "x-auth-request-user", "cookie"):
        assert h not in sent.headers
    assert "set-cookie" not in r.headers
    assert r.headers["x-upstream"] == "1"


def test_requires_login(upstream: Upstream, sockets: FakeSocket) -> None:
    r = build(upstream, sockets, user=False).get(f"{PREFIX}/v1/info")
    assert r.status_code == 401
    assert upstream.requests == []


def test_agents_list_filtered(client: TestClient) -> None:
    r = client.get(f"{PREFIX}/v1/agents")
    assert [a["name"] for a in r.json()["data"]] == ["genius"]


def test_session_create_trimmed_and_forced(client: TestClient, upstream: Upstream) -> None:
    body = {
        "agent_id": AGENT_ID,
        "title": "t",
        "host_type": "local",
        "host_id": "h1",
        "workspace": "/srv/work",
        "model": "x",
        "sandbox_provider": "modal",
    }
    r = client.post(f"{PREFIX}/v1/sessions", json=body)
    assert r.status_code == 200
    assert json.loads(upstream.last.content) == {
        "agent_id": AGENT_ID,
        "title": "t",
        "host_type": "managed",
        "sandbox_provider": "kubernetes",
    }


def test_session_create_other_agent_denied(client: TestClient, upstream: Upstream) -> None:
    r = client.post(f"{PREFIX}/v1/sessions", json={"agent_id": "p", "title": "t"})
    assert r.status_code == 403
    assert [q.url.path for q in upstream.requests] == ["/v1/agents"]


def test_session_patch_trimmed(client: TestClient, upstream: Upstream) -> None:
    r = client.patch(f"{PREFIX}/v1/sessions/s1", json={"title": "新标题", "owner": "u2"})
    assert r.status_code == 200
    assert json.loads(upstream.last.content) == {"title": "新标题"}


@pytest.mark.parametrize(
    ("event", "ok"),
    [
        ({"type": "message", "data": {"role": "user", "content": []}}, True),
        ({"type": "interrupt", "data": {}}, True),
        ({"type": "terminal_input", "data": {}}, False),
        ({"type": "message", "tools": ["shell"]}, False),
    ],
)
def test_events_checked(
    client: TestClient, upstream: Upstream, event: dict[str, Any], ok: bool
) -> None:
    r = client.post(f"{PREFIX}/v1/sessions/s1/events", json=event)
    assert (r.status_code == 200) is ok


def test_sse_streamed(client: TestClient) -> None:
    with client.stream("GET", f"{PREFIX}/v1/sessions/s1/stream") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        assert b"".join(r.iter_bytes()) == b"data: {}\n\n"


def test_upstream_down(upstream: Upstream, sockets: FakeSocket) -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    upstream.handler = boom  # type: ignore[method-assign]
    r = build(upstream, sockets).get(f"{PREFIX}/v1/info")
    assert (r.status_code, r.json()["code"]) == (502, "agent.unavailable")


def test_websocket_relay(client: TestClient, sockets: FakeSocket) -> None:
    client.cookies.set("ctx_session", "s")
    with client.websocket_connect(
        f"{PREFIX}/v1/sessions/updates?x=1", headers={"Origin": "http://testserver"}
    ) as ws:
        assert ws.receive_text() == '{"type":"hello"}'
        ws.send_text("ping")
        assert ws.receive_text() == "echo:ping"
    path, headers = sockets.opened[0]
    assert path == "/v1/sessions/updates?x=1"
    assert headers["Authorization"] == "Bearer omni:user-access"


def test_websocket_wrong_origin(client: TestClient, sockets: FakeSocket) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as info,
        client.websocket_connect(
            f"{PREFIX}/v1/sessions/updates", headers={"Origin": "https://evil.example.com"}
        ) as ws,
    ):
        ws.receive_text()
    assert info.value.code == 4403
    assert sockets.opened == []
