"""仅在批准的隔离窗口运行。导入和收集阶段不加载会话。"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import pytest

pytestmark = pytest.mark.cluster


def ids(label: str) -> list[str]:
    return [str(UUID(value)) for value in os.environ["CTX_E2E_047_" + label].split(",")]


@contextmanager
def actor(role: str) -> Iterator[httpx.Client]:
    if os.environ.get("CTX_E2E_047") != "1":
        pytest.skip("047 隔离窗口未启用")
    origin = os.environ["CTX_E2E_047_ORIGIN"]
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or origin != "https://" + parsed.netloc
    ):
        pytest.fail("必须提供隔离窗口核定的 HTTPS BFF 源")
    with httpx.Client(
        base_url=origin + "/bff/v1/", trust_env=False, follow_redirects=False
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


def collect(client: httpx.Client, route: str, **params: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    while True:
        page = read(client, route, limit=100, **params)
        if route.endswith("/assets"):
            assert page["state"] == "ready"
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
