"""047 扩展只使用本人可核实的 OM 字段。"""

from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.app.members import Access, MemberReader
from contexture_core.errors import ContextureError

A, B, C, D, R, P, X = (str(UUID(int=i)) for i in range(1, 8))
ACCESS: Access = {"memberUsers": "visible", "memberTeams": "denied"}
ROLE = {"type": "role", "id": R, "name": "reader"}
PERSONA = {"type": "persona", "id": P, "name": "staff"}
DOMAIN = {"type": "domain", "id": D, "name": "研发", "fullyQualifiedName": "org.rd"}
USER: dict[str, Any] = dict(
    id=A,
    name="Alice",
    isBot=False,
    isAdmin=True,
    email="a@example.org",
    isEmailVerified=True,
    roles=[ROLE, dict(ROLE, id=X, name="secret")],
    inheritedRoles=[ROLE],
    domains=[DOMAIN, dict(DOMAIN, id=X, name="secret")],
    personas=[],
    inheritedPersonas=[PERSONA],
    defaultPersona=PERSONA,
)


def permission(path: str, full: bool = True) -> dict[str, Any]:
    kind, key = path.split("/")[-2:]
    return {
        "resource": kind,
        "permissions": [
            {
                "operation": "ViewAll" if full else "ViewBasic",
                "access": "deny" if key == X else "allow",
            }
        ],
    }


async def test_admin_scan_search_cursor_and_batch_roles() -> None:
    calls: list[str] = []

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        calls.append(path)
        if path.startswith("/permissions/"):
            return permission(path)
        assert path == "/users"
        assert "roles" in params["fields"] and "teams" not in params["fields"]
        pages: dict[str | None, Any] = {
            None: {"data": [USER, dict(USER, id=B, isAdmin=False)], "paging": {"after": "mid"}},
            "mid": {"data": [], "paging": {"after": "tail"}},
            "tail": {
                "data": [
                    dict(USER, id=D, isAdmin=1),
                    dict(USER, id=X),
                    dict(USER, id=C, name="ALINA"),
                ],
                "paging": {},
            },
        }
        return pages[params.get("after")]

    read = MemberReader(get)
    ctx = user_context()
    args = dict(q=" ALi ", limit=1, adminsOnly=True)
    first = await read(ctx, "listMemberUsers", args, ACCESS)
    row = first["items"][0]
    assert row["isAdmin"] is True and row["contactEmail"] == USER["email"]
    assert row["roles"] == {"state": "ready", "value": {"direct": [ROLE], "inherited": [ROLE]}}
    assert "secret" not in str(first)
    assert calls.count("/permissions/role/" + R) == 1
    second = await read(ctx, "listMemberUsers", dict(args, after=first["next"]), ACCESS)
    assert [r["user"]["id"] for r in second["items"]] == [C]
    assert "next" not in second
    with pytest.raises(ContextureError) as exc:
        await read(ctx, "listMemberUsers", dict(q="ali", limit=1, after=first["next"]), ACCESS)
    assert exc.value.status_code == 409
    assert (await read(ctx, "listMemberUsers", dict(q="lina", adminsOnly=True), ACCESS))[
        "items"
    ] == second["items"]


@pytest.mark.parametrize("full", [True, False])
async def test_detail_domains_and_held_default(full: bool) -> None:
    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return permission(path, full)
        assert path == "/users/" + A
        fields = params.get("fields", "").split(",")
        assert full or not {"domains", "defaultPersona", "personas"}.intersection(fields)
        return {
            k: v for k, v in USER.items() if k not in ("domains", "defaultPersona") or k in fields
        }

    labels = AsyncMock(return_value={P: dict(PERSONA, nameCollision=True)})
    data = await MemberReader(get, labels=labels)(
        user_context(), "getMemberUser", {"userId": A}, ACCESS
    )
    assert data["contactEmail"] == USER["email"] and data["isAdmin"] is True
    assert "secret" not in str(data)
    if full:
        assert data["domains"] == {"state": "ready", "value": [{"fqn": "org.rd", "name": "研发"}]}
        assert data["defaultPersona"] == {
            "state": "ready",
            "value": dict(PERSONA, disambiguate=True),
        }
        labels.assert_awaited_once()
    else:
        assert data["domains"] == data["defaultPersona"] == {"state": "denied"}
        labels.assert_not_awaited()


@pytest.mark.parametrize(
    "email,verified", [("u@CONTEXTURE.local.", True), ("a@b.org", 1), ("bad", True)]
)
async def test_unverified_fields(email: str, verified: Any) -> None:
    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return permission(path)
        user = dict(
            USER,
            email=email,
            isEmailVerified=verified,
            isAdmin="true",
            defaultPersona=None,
            domains=None,
        )
        return {"data": [user], "paging": {}} if path == "/users" else user

    read = MemberReader(get)
    detail = await read(user_context(), "getMemberUser", {"userId": A}, ACCESS)
    row = (await read(user_context(), "listMemberUsers", {}, ACCESS))["items"][0]
    for item in (detail, row):
        assert "contactEmail" not in item and "isAdmin" not in item
    assert detail["domains"] == {"state": "unavailable"}
    assert detail["defaultPersona"] == {"state": "ready", "value": None}


async def test_enrich_only_delivered_nodes(monkeypatch: pytest.MonkeyPatch) -> None:
    from contexture_bff.app import members

    calls: list[tuple[str, bool]] = []

    async def enrich(tree: Any, node: Any, access: Access, *, detail: bool = False) -> Any:
        calls.append((node["team"]["id"], detail))
        return {"subscription": "news"} if detail else {"childCount": 0}

    monkeypatch.setattr(members, "enrich_team", enrich)
    monkeypatch.setattr(members, "organization", AsyncMock(return_value={"name": "org"}))

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return permission(path)
        teams = [
            dict(id=i, name=i, teamType="Group", defaultRoles=[], defaultPersona=None)
            for i in (A, B, C)
        ]
        return {"data": teams, "paging": {}} if path == "/teams" else teams[1]

    read = MemberReader(get)
    ctx = user_context()
    access: Access = {"memberTeams": "visible"}
    assert await read(ctx, "getMemberOrganization", {}, access) == {"name": "org"}
    first = await read(ctx, "listMemberTeams", {"limit": 1}, access)
    second = await read(ctx, "listMemberTeams", {"limit": 1, "after": first["next"]}, access)
    assert calls == [(A, False), (B, False)]
    assert second["items"][0]["childCount"] == 0
    data = await read(ctx, "getMemberTeam", {"teamId": B}, access)
    assert data["node"]["childCount"] == 0 and data["subscription"] == "news"
    assert calls[2:] == [(B, False), (B, True)]


@pytest.mark.parametrize("missing", [True, False])
async def test_default_never_grants_a_persona(missing: bool) -> None:
    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return permission(path)
        user = dict(USER, inheritedPersonas=[], domains=[], isAdmin=False)
        if missing:
            user.pop("defaultPersona")
        return user

    labels = AsyncMock()
    detail = await MemberReader(get, labels=labels)(
        user_context(), "getMemberUser", {"userId": A}, ACCESS
    )
    assert detail["isAdmin"] is False
    assert detail["domains"] == {"state": "ready", "value": []}
    assert detail["defaultPersona"] == {"state": "unavailable" if missing else "denied"}
    assert detail["personas"]["value"] == {"direct": [], "inherited": []}
    labels.assert_not_awaited()
