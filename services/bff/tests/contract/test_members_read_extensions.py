"""047 只读扩展，沿用浏览器会话与已核权读取边界。"""

import asyncio
from typing import Any

import pytest
from contract.test_members_api import BLOCK, CASES, ID, NODE, USER, LocalClient, url
from contract.test_members_api import local as local
from contract.test_members_api import session as session

Session = tuple[LocalClient, Any]
DOMAIN = {"fqn": "org.rd", "name": "研发"}
PROFILE = {
    "description": "说明",
    "email": "team@example.org",
    "subscription": "订阅",
    "domains": [DOMAIN],
    "owners": [{"type": "user", "id": ID}, NODE["team"]],
    "userCount": 0,
}
ORG = dict(PROFILE, name="组织")
EXTRA = {"contactEmail": "user@example.org", "isAdmin": False}
COUNTS = dict(NODE, description="组", childCount=0, userCount=2, assetCount=1)


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/organization", ORG),
        ("/organization", {}),
        ("/teams", {"items": [COUNTS]}),
        ("/teams/{teamId}", {**CASES["/teams/{teamId}"], **PROFILE, "node": COUNTS}),
        ("/users", {"items": [{"user": USER, "roles": BLOCK, **EXTRA}]}),
        (
            "/users/{userId}",
            {
                **CASES["/users/{userId}"],
                **EXTRA,
                "domains": {"state": "ready", "value": [DOMAIN]},
                "defaultPersona": {"state": "ready", "value": None},
            },
        ),
    ],
)
async def test_projection(session: Session, path: str, body: dict[str, Any]) -> None:
    client, rt = session
    rt.read.return_value = body
    response = await client.get(url(path))
    assert response.status_code == 200 and response.json() == body
    assert response.headers["cache-control"] == "no-store"
    if path == "/organization":
        assert rt.read.await_args.args[1:3] == ("getMemberOrganization", {})
        assert rt.audit.await_args.args[1]["basis"] == "personal+memberTeams"


@pytest.mark.parametrize("query", ["", "adminsOnly=true&", "adminsOnly=false&"])
async def test_filter_and_cursor(session: Session, query: str) -> None:
    client, rt = session
    rt.read.return_value = {"items": [], "next": "next_1"}
    response = await client.get(url("/users") + "?" + query + "q=abc&after=key_1&limit=3")
    assert response.status_code == 200 and response.json()["next"] == "next_1"
    params = rt.read.await_args.args[2]
    assert params.get("adminsOnly", False) is ("true" in query)
    assert (params["q"], params["after"], params["limit"]) == ("abc", "key_1", 3)
    assert rt.audit.await_args.args[1]["targets"] == {}


@pytest.mark.parametrize(
    "path",
    [
        "/users?adminsOnly=true&adminsOnly=false",
        "/users?adminsOnly=unknown",
        "/users?adminsOnly=true&after=!",
        "/teams?adminsOnly=true",
        "/organization?after=key",
    ],
)
async def test_bad_query(session: Session, path: str) -> None:
    client, rt = session
    assert (await client.get(url(path))).status_code == 422
    rt.read.assert_not_awaited()


async def test_session_only(local: LocalClient) -> None:
    assert (await local.get(url("/organization"))).status_code == 401
    assert (await local.post(url("/organization"))).status_code == 405


@pytest.mark.parametrize(("permission", "status"), [("denied", 403), ("unknown", 503)])
async def test_team_gate(session: Session, permission: str, status: int) -> None:
    client, rt = session
    rt.access.return_value["memberTeams"] = permission
    assert (await client.get(url("/organization"))).status_code == status
    rt.read.assert_not_awaited()
    assert rt.audit.await_args.args[1]["status"] == status


async def test_timeout(session: Session) -> None:
    client, rt = session

    async def slow(*args: Any) -> None:
        await asyncio.sleep(10)

    rt.timeout = 0.1
    rt.read.side_effect = slow
    response = await client.get(url("/organization"))
    assert response.status_code == 504 and response.json()["code"] == "members.timeout"
    assert rt.audit.await_args.args[1]["status"] == 504


@pytest.mark.parametrize("permission", ["denied", "unknown"])
async def test_hide_user_data(session: Session, permission: str) -> None:
    client, rt = session
    rt.access.return_value["memberUsers"] = permission
    for path, body in [
        ("/organization", ORG),
        ("/teams/{teamId}", {**CASES["/teams/{teamId}"], **PROFILE, "node": COUNTS}),
        ("/teams", {"items": [COUNTS]}),
    ]:
        rt.read.return_value = body
        response = await client.get(url(path))
        assert response.status_code == 502 and "userCount" not in response.text
    rt.read.return_value = {"owners": [USER], "name": "组织"}
    response = await client.get(url("/organization"))
    assert response.status_code == 200 and response.json() == {"name": "组织"}


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/organization", {"owners": [dict(USER, password="private")]}),
        ("/organization", {"userCount": -1}),
        ("/organization", {"email": None}),
        ("/users", {"items": [{"user": USER, "isAdmin": 1}]}),
        ("/teams", {"items": [dict(COUNTS, childCount=True)]}),
        ("/teams", {"items": [dict(COUNTS, teamType="Department")]}),
        ("/teams", {"items": [dict(COUNTS, assetCount=-1)]}),
    ],
)
async def test_invalid_projection(session: Session, path: str, body: dict[str, Any]) -> None:
    client, rt = session
    rt.read.return_value = body
    response = await client.get(url(path))
    assert response.status_code == 502 and "private" not in response.text
