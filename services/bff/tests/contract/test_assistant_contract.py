"""007 T021：助手接口的请求 / 响应 / 错误码符合 bff.yaml 0.4.0。"""

import jsonschema
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeOidc, FakeSessions, user_context
from contract_helpers import ERROR, check
from fastapi.testclient import TestClient
from omnigent_fake import FakeOmnigent

from contexture_bff.api.deps import current_context
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings

BASE = "/bff/v1/assistant/sessions"
CTX = {"kind": "asset", "entity_type": "table", "fqn": "a.b.c.t", "display_name": "工单"}


def make(omni: FakeOmnigent) -> TestClient:
    app = create_app(
        BffSettings(tenant_id="local", public_url="http://testserver"),
        services=Services(
            sessions=FakeSessions(),
            oidc=FakeOidc(),
            object_types=FakeObjectTypes(),
            object_data=FakeObjectData(),
            authenticator=None,
            omnigent=omni.client(),
        ),
    )
    app.dependency_overrides[current_context] = lambda: user_context()
    return TestClient(app)


def error(body: object, code: str) -> None:
    jsonschema.validate(body, ERROR)
    assert body["code"] == code  # type: ignore[index]


def test_session_lifecycle_matches_contract() -> None:
    omni = FakeOmnigent()
    c = make(omni)
    created = c.post(BASE, json={"title": "t", "first_message": {"text": "q", "context": CTX}})
    assert created.status_code == 201
    check(created.json(), "AssistantSession")
    sid = created.json()["session_id"]
    listed = c.get(BASE)
    assert listed.status_code == 200
    for s in listed.json()["items"]:
        check(s, "AssistantSession")
    sent = c.post(f"{BASE}/{sid}/messages", json={"text": "再问", "context": None})
    assert sent.status_code == 202
    check(sent.json(), "MessageAccepted")
    items = c.get(f"{BASE}/{sid}/items")
    assert items.status_code == 200
    for item in items.json()["items"]:
        check(item, "SessionItem")
    assert items.json()["items"][0]["page_context"] == CTX


def test_error_codes_match_contract() -> None:
    omni = FakeOmnigent()
    c = make(omni)
    error(c.get(f"{BASE}/conv_missing/items").json(), "agent.session_not_found")
    sid = omni.add_session("access-token")
    bad = c.post(f"{BASE}/{sid}/messages", json={"text": "q", "context": {**CTX, "fqn": "x\ny"}})
    assert bad.status_code == 422
    error(bad.json(), "agent.invalid_context")
    omni.down = True
    down = c.get(BASE)
    assert down.status_code == 502
    error(down.json(), "agent.unavailable")
