"""仅在批准的隔离窗口运行。导入和收集阶段不加载会话。"""

import json
import math
import os
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any, TextIO
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
import pytest

pytestmark = pytest.mark.cluster


def require_window() -> None:
    if os.environ.get("CTX_E2E_047") != "1":
        pytest.skip("047 隔离窗口未启用")


def ids(label: str) -> list[str]:
    require_window()
    return [str(UUID(value)) for value in os.environ["CTX_E2E_047_" + label].split(",")]


@contextmanager
def actor(role: str) -> Generator[httpx.Client]:
    require_window()
    origin = os.environ["CTX_E2E_047_ORIGIN"]
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or origin != "https://" + parsed.netloc
    ):
        pytest.fail("必须提供隔离窗口核定的 HTTPS BFF 源")
    seconds = float(os.environ["CTX_E2E_047_CLIENT_SECONDS"])
    if not math.isfinite(seconds) or seconds <= 0:
        pytest.fail("047 客户端等待秒数必须为有限正数")
    with httpx.Client(
        base_url=origin + "/bff/v1/",
        trust_env=False,
        follow_redirects=False,
        timeout=seconds,
    ) as client:
        if role:
            client.cookies.set("ctx_session", os.environ["CTX_E2E_047_SESSION_" + role])
        yield client


def read(client: httpx.Client, route: str, expected: int = 200, **params: Any) -> dict[str, Any]:
    reply = client.get("members/" + route, params=params)
    assert reply.status_code == expected
    body = reply.json()
    if expected == 200:
        assert "no-store" in reply.headers["cache-control"]
    else:
        assert body.get("code") and not {"items", "user", "node", "asset"} & body.keys()
    return body


def collect(
    client: httpx.Client, route: str, *, size: int = 100, **params: Any
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    while True:
        page = read(client, route, limit=size, **params)
        if route.endswith("/assets"):
            assert page["state"] == "ready"
        assert len(page["items"]) <= size
        items.extend(page["items"])
        if "next" not in page:
            return items
        cursor = page["next"]
        assert cursor and cursor not in seen
        seen.add(cursor)
        params["after"] = cursor


@pytest.mark.parametrize("role", ["BOTH", "USERS", "TEAMS", "NEITHER"])
def test_entry_and_request_permissions(role: str) -> None:
    with actor(role) as client:
        response = client.get("settings/access")
        assert response.status_code == 200
        entry = response.json()
        for kind in ("users", "teams"):
            visible = role in ("BOTH", kind.upper())
            assert entry["member" + kind.title()] == ("visible" if visible else "denied")
            read(client, kind, 200 if visible else 403, limit=1)


@pytest.mark.parametrize("role", ["", "EXPIRED"])
def test_session_loss(role: str) -> None:
    with actor(role) as client:
        for route in ("users", "teams"):
            read(client, route, 401)


def identity(client: httpx.Client) -> tuple[str, str, object]:
    session = client.get("shell/session")
    assert session.status_code == 200
    body = session.json()
    return body["user"]["tenant_id"], body["user"]["user_id"], body["currentDomain"]


def next_event(stream: TextIO, trace: str) -> dict[str, Any]:
    # 只接收请求开始后追加的同 trace 公共审计，不读取历史结论。
    until = time.monotonic() + int(os.environ["CTX_E2E_047_AUDIT_SECONDS"])
    line = ""
    while time.monotonic() < until:
        line += stream.readline()
        if not line.endswith("\n"):
            time.sleep(0.1)
            continue
        event: dict[str, Any] = json.loads(line)
        line = ""
        if (
            event["trace_id"] == trace
            and event.get("result_summary", {}).get("caller") == "members"
        ):
            return event
    pytest.fail("未收到同 trace 的成员审计")


def test_revoked_in_same_session() -> None:
    with (
        actor("REVOKE") as client,
        open(os.environ["CTX_E2E_047_AUDIT"], encoding="utf-8") as stream,
    ):
        tenant, user, _ = identity(client)
        for status, state in ((200, "visible"), (403, "denied")):
            if status == 403:
                assert (
                    input("由夹具负责人撤销该用户查看用户权限，生效后输入 revoked：") == "revoked"
                )
            assert identity(client)[:2] == (tenant, user)
            access = client.get("settings/access")
            assert access.status_code == 200 and access.json()["memberUsers"] == state
            trace = uuid4().hex
            stream.seek(0, os.SEEK_END)
            result = client.get(
                "members/users",
                params={"limit": 1},
                headers={"traceparent": f"00-{trace}-{uuid4().hex[:16]}-01"},
            )
            assert result.status_code == status
            event = next_event(stream, trace)
            assert (event["tenant_id"], event["user_id"]) == (tenant, user)
            assert event["agent_id"] and event["token_id"] not in ("", "unknown", None)
            assert event["resource"]["ref"] == "listMemberUsers"
            assert event["policy_refs"] == ["personal.memberUsers"]
            summary = event["result_summary"]
            assert summary["token_source"] == "session" and summary["operation"] == "read"
            if status == 200:
                assert input("核对同 trace 的 OM 本人委托，输入主体 ID（禁止令牌）：") == user
                assert event["action"] == "read" and summary["outcome"] == "completed"
                assert summary["row_count"] == len(result.json()["items"]) == 1
            else:
                assert result.json()["trace_id"] == trace and "items" not in result.json()
                assert event["action"] == "authz_deny" and event["decision"] == "deny"
                assert summary["outcome"] == "denied" and "row_count" not in summary
