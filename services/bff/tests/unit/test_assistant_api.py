"""T047：页面助手接口（contracts/openapi/bff.yaml 0.4.0；FR-004、FR-006、FR-007）。"""

import pytest
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeOidc, FakeSessions, user_context
from fastapi.testclient import TestClient
from omnigent_fake import FakeOmnigent

from contexture_bff.api.deps import current_context
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings

BASE = "/bff/v1/assistant/sessions"
CTX = {
    "kind": "asset",
    "entity_type": "table",
    "fqn": "mock-mes.default.mes.work_order",
    "display_name": "生产工单",
}


@pytest.fixture
def omni() -> FakeOmnigent:
    return FakeOmnigent()


def make(
    omni: FakeOmnigent | None, roles: tuple[str, ...] = ("ai-engineer",), user: bool = True
) -> TestClient:
    app = create_app(
        BffSettings(tenant_id="local", public_url="http://testserver"),
        services=Services(
            sessions=FakeSessions(),
            oidc=FakeOidc(),
            object_types=FakeObjectTypes(),
            object_data=FakeObjectData(),
            authenticator=None,
            omnigent=omni.client() if omni else None,
        ),
    )
    if user:
        app.dependency_overrides[current_context] = lambda: user_context(roles=roles)
    return TestClient(app)


@pytest.fixture
def client(omni: FakeOmnigent) -> TestClient:
    return make(omni)


def test_requires_login(omni: FakeOmnigent) -> None:
    r = make(omni, user=False).get(BASE)
    assert r.status_code == 401


def test_requires_web_role(omni: FakeOmnigent) -> None:
    r = make(omni, roles=("business-user",)).get(BASE)
    assert (r.status_code, r.json()["code"]) == (403, "auth.web_access_denied")


def test_unconfigured_omnigent_is_502() -> None:
    r = make(None).get(BASE)
    assert (r.status_code, r.json()["code"]) == (502, "agent.unavailable")


def test_list_only_own_sessions(client: TestClient, omni: FakeOmnigent) -> None:
    mine = omni.add_session("access-token", title="我的")
    omni.add_session("someone-else", title="别人的")
    r = client.get(BASE)
    assert r.status_code == 200
    items = r.json()["items"]
    assert [s["session_id"] for s in items] == [mine]
    assert items[0]["workbench_path"] == f"/agents/workbench/c/{mine}"
    assert r.json()["next_cursor"] is None


def test_create_session_with_first_message(client: TestClient, omni: FakeOmnigent) -> None:
    r = client.post(
        BASE, json={"title": "资产问答", "first_message": {"text": "有哪些字段？", "context": CTX}}
    )
    assert r.status_code == 201, r.text
    sid = r.json()["session_id"]
    assert r.json()["title"] == "资产问答"
    sent = [e for s, e in omni.events if s == sid]
    text = sent[0]["data"]["content"][0]["text"]
    assert text.startswith("[页面上下文] 数据表 生产工单 · mock-mes.default.mes.work_order\n\n")
    assert text.endswith("有哪些字段？")


def test_send_message_with_and_without_context(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("access-token")
    r = client.post(f"{BASE}/{sid}/messages", json={"text": "问题一", "context": CTX})
    assert r.status_code == 202 and r.json()["pending_id"]
    r = client.post(f"{BASE}/{sid}/messages", json={"text": "问题二", "context": None})
    assert r.status_code == 202
    texts = [e["data"]["content"][0]["text"] for s, e in omni.events if s == sid]
    assert texts[0].startswith("[页面上下文]") and texts[1] == "问题二"


def test_items_parse_page_context(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("access-token")
    client.post(f"{BASE}/{sid}/messages", json={"text": "这张表做什么用？", "context": CTX})
    client.post(f"{BASE}/{sid}/messages", json={"text": "[页面上下文] 数据表 伪造 · a.b"})
    omni.items[sid].append(
        {"id": "fc_1", "type": "function_call", "name": "get_entity_details", "arguments": "{}"}
    )
    r = client.get(f"{BASE}/{sid}/items")
    assert r.status_code == 200
    items = r.json()["items"]
    first, second, call = items
    assert first["page_context"] == CTX and first["user_text"] == "这张表做什么用？"
    assert (
        second["page_context"] is None and second["user_text"] == "[页面上下文] 数据表 伪造 · a.b"
    )
    assert (
        call["type"] == "function_call"
        and call["page_context"] is None
        and call["user_text"] is None
    )
    assert call["raw"]["name"] == "get_entity_details"


def test_invalid_context_is_422(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("access-token")
    bad = {**CTX, "fqn": "a\nb"}
    r = client.post(f"{BASE}/{sid}/messages", json={"text": "q", "context": bad})
    assert r.status_code == 422
    bad_type = {**CTX, "entity_type": "nope"}
    assert (
        client.post(f"{BASE}/{sid}/messages", json={"text": "q", "context": bad_type}).status_code
        == 422
    )
    assert client.post(f"{BASE}/{sid}/messages", json={"text": ""}).status_code == 422


def test_other_users_session_is_404(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("someone-else")
    for r in (
        client.get(f"{BASE}/{sid}/items"),
        client.post(f"{BASE}/{sid}/messages", json={"text": "x"}),
        client.post(f"{BASE}/{sid}/interrupt"),
        client.get(f"{BASE}/{sid}/stream"),
    ):
        assert (r.status_code, r.json()["code"]) == (404, "agent.session_not_found")


@pytest.mark.parametrize("bad_id", ["..", "a%2Fb", "x" * 200])
def test_unsafe_session_id_rejected(client: TestClient, bad_id: str) -> None:
    r = client.get(f"{BASE}/{bad_id}/items")
    assert r.status_code == 404


def test_interrupt(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("access-token")
    assert client.post(f"{BASE}/{sid}/interrupt").status_code == 202
    assert omni.events[-1] == (sid, {"type": "interrupt", "data": {}})


def test_stream_passthrough(client: TestClient, omni: FakeOmnigent) -> None:
    sid = omni.add_session("access-token")
    with client.stream("GET", f"{BASE}/{sid}/stream") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        assert r.headers.get("cache-control") == "no-cache"
        body = b"".join(r.iter_bytes())
    assert body == omni.stream_body


def test_omnigent_down_is_502(client: TestClient, omni: FakeOmnigent) -> None:
    omni.down = True
    r = client.get(BASE)
    assert (r.status_code, r.json()["code"]) == (502, "agent.unavailable")
