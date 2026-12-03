"""T045：BFF 的 Omnigent 原始 REST 客户端（research R2–R4，E2 实测）。"""

import json
from typing import Any

import httpx
import pytest
from bff_fakes import user_context

from contexture_bff.adapters.omnigent import OmnigentClient
from contexture_core.errors import ContextureError

BASE = "http://omnigent.example.svc"
AGENT_ID = "a" * 32


class Exchanger:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def exchange(self, subject_token: str, audience: str) -> str:
        self.calls.append((subject_token, audience))
        return "omni-token"


class Omni:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.override: dict[tuple[str, str], httpx.Response] = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        key = (request.method, request.url.path)
        if key in self.override:
            return self.override[key]
        assert request.headers["authorization"] == "Bearer omni-token"
        if key == ("GET", "/v1/agents"):
            return httpx.Response(
                200,
                json={"data": [{"id": "x", "name": "polly"}, {"id": AGENT_ID, "name": "genius"}]},
            )
        if key == ("GET", "/v1/sessions"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "s1",
                            "title": "t",
                            "status": "idle",
                            "updated_at": 1764720000,
                            "agent_id": AGENT_ID,
                        }
                    ],
                    "has_more": True,
                    "last_id": "s1",
                },
            )
        if key == ("POST", "/v1/sessions"):
            return httpx.Response(
                201,
                json={
                    "id": "s2",
                    "title": None,
                    "status": "idle",
                    "created_at": 1764720000,
                    "updated_at": None,
                    "agent_id": AGENT_ID,
                },
            )
        if key == ("GET", "/v1/sessions/s1/items"):
            return httpx.Response(
                200,
                json={"data": [{"id": "i1", "type": "message", "role": "user"}], "has_more": False},
            )
        if key == ("POST", "/v1/sessions/s1/events"):
            return httpx.Response(202, json={"pending_id": "p1"})
        raise AssertionError(key)


@pytest.fixture
def omni() -> Omni:
    return Omni()


@pytest.fixture
def exchanger() -> Exchanger:
    return Exchanger()


@pytest.fixture
def client(omni: Omni, exchanger: Exchanger) -> OmnigentClient:
    http = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(omni.handler))
    return OmnigentClient(
        base_url=BASE,
        exchanger=exchanger,
        audience="contexture-omnigent",
        agent_name="genius",
        http=http,
    )


async def test_token_exchanged_for_omnigent_audience(
    client: OmnigentClient, exchanger: Exchanger
) -> None:
    await client.list_sessions(user_context(token="user-access"), limit=10, cursor=None)
    assert exchanger.calls == [("user-access", "contexture-omnigent")]


async def test_list_sessions_mine_by_update(client: OmnigentClient, omni: Omni) -> None:
    page = await client.list_sessions(user_context(), limit=10, cursor="c0")
    params = omni.requests[-1].url.params
    assert params["visibility"] == "mine"
    assert params["sort_by"] == "updated_at" and params["order"] == "desc"
    assert params["limit"] == "10" and params["after"] == "c0"
    assert page.next_cursor == "s1"
    s = page.items[0]
    assert (s.session_id, s.title, s.status) == ("s1", "t", "idle")
    assert s.updated_at.year == 2025
    assert s.workbench_path == "/agents/workbench/c/s1"


async def test_create_session_forces_managed_sandbox(client: OmnigentClient, omni: Omni) -> None:
    created = await client.create_session(user_context(), title="新对话")
    body = json.loads(omni.requests[-1].content)
    assert body == {
        "agent_id": AGENT_ID,
        "title": "新对话",
        "host_type": "managed",
        "sandbox_provider": "kubernetes",
    }
    assert created.session_id == "s2" and created.title == "新对话"
    # Agent ID 按名称解析一次后缓存
    await client.create_session(user_context(), title=None)
    assert [r.url.path for r in omni.requests].count("/v1/agents") == 1
    assert "title" not in json.loads(omni.requests[-1].content)


async def test_agent_missing(client: OmnigentClient, omni: Omni) -> None:
    omni.override[("GET", "/v1/agents")] = httpx.Response(
        200, json={"data": [{"id": "x", "name": "polly"}]}
    )
    with pytest.raises(ContextureError) as info:
        await client.create_session(user_context(), title=None)
    assert info.value.code == "agent.unavailable"


async def test_items_ascending(client: OmnigentClient, omni: Omni) -> None:
    items = await client.items(user_context(), "s1", after="i0", limit=50)
    params = omni.requests[-1].url.params
    assert params["order"] == "asc" and params["after"] == "i0" and params["limit"] == "50"
    assert items == [{"id": "i1", "type": "message", "role": "user"}]


async def test_send_message_and_interrupt(client: OmnigentClient, omni: Omni) -> None:
    pending = await client.send_message(user_context(), "s1", "你好")
    assert pending == "p1"
    assert json.loads(omni.requests[-1].content) == {
        "type": "message",
        "data": {"role": "user", "content": [{"type": "input_text", "text": "你好"}]},
    }
    await client.interrupt(user_context(), "s1")
    assert json.loads(omni.requests[-1].content) == {"type": "interrupt", "data": {}}


@pytest.mark.parametrize(
    ("status", "code", "http_status"),
    [
        (404, "agent.session_not_found", 404),
        (403, "agent.capability_not_enabled", 403),
        (401, "auth.session_expired", 401),
        (500, "agent.unavailable", 502),
        (503, "agent.unavailable", 502),
    ],
)
async def test_error_mapping(
    client: OmnigentClient, omni: Omni, status: int, code: str, http_status: int
) -> None:
    omni.override[("GET", "/v1/sessions/s1/items")] = httpx.Response(status, json={"detail": "x"})
    with pytest.raises(ContextureError) as info:
        await client.items(user_context(), "s1", after=None, limit=10)
    assert (info.value.code, info.value.status_code) == (code, http_status)


async def test_network_error(exchanger: Exchanger) -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    http = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(boom))
    c = OmnigentClient(
        base_url=BASE, exchanger=exchanger, audience="a", agent_name="genius", http=http
    )
    with pytest.raises(ContextureError) as info:
        await c.list_sessions(user_context(), limit=1, cursor=None)
    assert info.value.code == "agent.unavailable"


async def test_stream_passthrough(exchanger: Exchanger) -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["accept"] = request.headers.get("accept")
        seen["last"] = request.headers.get("last-event-id")
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=b'data: {"type":"x"}\n\n'
        )

    http = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    c = OmnigentClient(
        base_url=BASE, exchanger=exchanger, audience="a", agent_name="genius", http=http
    )
    chunks = [chunk async for chunk in c.stream(user_context(), "s1", last_event_id="e9")]
    assert b"".join(chunks) == b'data: {"type":"x"}\n\n'
    assert seen == {"path": "/v1/sessions/s1/stream", "accept": "text/event-stream", "last": "e9"}


async def test_stream_not_found(exchanger: Exchanger) -> None:
    http = httpx.AsyncClient(
        base_url=BASE, transport=httpx.MockTransport(lambda r: httpx.Response(404, json={}))
    )
    c = OmnigentClient(
        base_url=BASE, exchanger=exchanger, audience="a", agent_name="genius", http=http
    )
    with pytest.raises(ContextureError) as info:
        await c.open_stream(user_context(), "s1", last_event_id=None)
    assert info.value.code == "agent.session_not_found"
