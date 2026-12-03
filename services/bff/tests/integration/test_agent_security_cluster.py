"""T077（US4，-m cluster）：会话只属于本人（FR-018）。

未开放能力在 BFF 与 Omnigent 两层拒绝（FR-020）。
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
from support.cluster import browser_session  # noqa: E402

pytestmark = pytest.mark.cluster
BASE = "/bff/v1/assistant/sessions"
PROXY = "/bff/v1/agent/omnigent"


def test_other_users_session_is_not_reachable() -> None:
    owner = browser_session("engineer1", "engineer1")
    other = browser_session("admin1", "admin1")
    created = owner.post(BASE, json={"title": "隔离测试"})
    assert created.status_code == 201, created.text
    sid = created.json()["session_id"]
    assert sid not in [s["session_id"] for s in other.get(BASE).json()["items"]]
    for resp in (
        other.get(f"{BASE}/{sid}/items"),
        other.post(f"{BASE}/{sid}/messages", json={"text": "越权"}),
        other.post(f"{BASE}/{sid}/interrupt"),
        other.get(f"{PROXY}/v1/sessions/{sid}"),
        other.get(f"{PROXY}/v1/sessions/{sid}/items"),
    ):
        assert resp.status_code in (403, 404), (resp.request.url, resp.status_code, resp.text[:200])
    assert owner.get(f"{BASE}/{sid}/items").status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/scheduled-tasks"),
        ("GET", "/v1/hosts"),
        ("GET", "/v1/sessions/x/resources/terminals"),
        ("POST", "/v1/agents"),
    ],
)
def test_capabilities_not_enabled_via_proxy(method: str, path: str) -> None:
    app = browser_session("engineer1", "engineer1")
    resp = app.request(method, f"{PROXY}{path}", json={} if method == "POST" else None)
    assert resp.status_code == 403
    assert resp.json()["code"] == "agent.capability_not_enabled"


def test_agent_list_only_default_agent() -> None:
    app = browser_session("engineer1", "engineer1")
    agents = app.get(f"{PROXY}/v1/agents").json()["data"]
    assert [a["name"] for a in agents] == ["genius"]


def test_session_create_forced_to_managed_sandbox() -> None:
    app = browser_session("engineer1", "engineer1")
    agent_id = app.get(f"{PROXY}/v1/agents").json()["data"][0]["id"]
    resp = app.post(
        f"{PROXY}/v1/sessions",
        json={"agent_id": agent_id, "title": "代理新建", "host_type": "local", "host_id": "h1"},
    )
    assert resp.status_code in (200, 201), resp.text[:300]
    session = app.get(f"{PROXY}/v1/sessions/{resp.json()['id']}").json()
    assert session.get("host_id") in (None, "") or session.get("host_type", "managed") == "managed"
