"""织境登录时在 OM 建档并同步团队成员。

005（research R13）：按令牌角色入组 admin / ai-engineer，其余角色忽略；已一致时不写；
OM 不可用时登录失败。
044（data-model“同步”）：按令牌 groups（组完整路径）同步组织团队成员，只加入与移出、不建团队；
组没有对应团队、团队不能放成员、组名派生不合法时跳过并回调 on_skip，不阻断登录；
只在“别名--”开头的团队与职能团队范围内移出（FR-004）。
"""

import json
from typing import Any

import httpx
import pytest

from contexture_bff.adapters.om_users import TEAMS, OmUserSync
from contexture_core.errors import ContextureError

ALIAS = "demo-factory"
QC_A = "demo-factory--工厂--质检--QC-A"
QC_B = "demo-factory--工厂--质检--QC-B"
ALLOWED_TEAM_PATCH_PATHS = ("/users/",)


class FakeOM:
    """teams: 名称 -> {id, teamType, users[]}。

    用户的团队由成员关系推出（与 OM fields=teams 一致）。
    """

    def __init__(
        self,
        users: dict[str, str],
        teams: dict[str, list[str]],
        types: dict[str, str] | None = None,
    ) -> None:
        self.users = dict(users)  # name -> id
        self.teams: dict[str, dict[str, Any]] = {
            name: {
                "id": f"team-{i}",
                "name": name,
                "teamType": (types or {}).get(name, "Group"),
                "users": list(members),
            }
            for i, (name, members) in enumerate(teams.items())
        }
        self.writes: list[tuple[str, str, Any]] = []
        self.requests: list[tuple[str, str]] = []
        self.down = False
        self.fail_writes: int | None = None  # 写操作返回该状态码
        # 模拟并发首次登录：POST /users 前另一请求已建档（并已入这些团队），本次 POST 得 409
        self.race_create: dict[str, list[str]] = {}

    def members(self) -> dict[str, list[str]]:
        return {name: list(t["users"]) for name, t in self.teams.items()}

    def _by_id(self, tid: str) -> dict[str, Any]:
        return next(t for t in self.teams.values() if t["id"] == tid)

    def transport(self) -> httpx.MockTransport:
        def handler(req: httpx.Request) -> httpx.Response:
            if self.down:
                return httpx.Response(503)
            if req.url.path.endswith("/protocol/openid-connect/token"):
                assert b"grant_type=client_credentials" in req.content
                return httpx.Response(200, json={"access_token": "sa-token", "expires_in": 300})
            assert req.headers["authorization"] == "Bearer sa-token"
            path = req.url.path.removeprefix("/api/v1")
            self.requests.append((req.method, path))
            is_write = req.method in ("POST", "PUT", "PATCH", "DELETE")
            if is_write and self.fail_writes and not (req.method == "POST" and path == "/users"):
                return httpx.Response(self.fail_writes, json={})
            if req.method == "GET" and path.startswith("/users/name/"):
                name = path.removeprefix("/users/name/")
                if name not in self.users:
                    return httpx.Response(404, json={})
                uid = self.users[name]
                body: dict[str, Any] = {"id": uid, "name": name}
                if req.url.params.get("fields") == "teams":
                    body["teams"] = [
                        {"id": t["id"], "name": t["name"], "type": "team"}
                        for t in self.teams.values()
                        if uid in t["users"]
                    ]
                return httpx.Response(200, json=body)
            if req.method == "POST" and path == "/users":
                body = json.loads(req.content)
                self.writes.append(("POST", path, body))
                if body["name"] in self.race_create:
                    uid = self.users[body["name"]] = "id-other-request"
                    for team in self.race_create.pop(body["name"]):
                        self.teams[team]["users"].append(uid)
                    return httpx.Response(409, json={"message": "Entity already exists"})
                self.users[body["name"]] = f"id-{body['name']}"
                return httpx.Response(201, json={"id": self.users[body["name"]], **body})
            if req.method == "GET" and path.startswith("/teams/name/"):
                name = path.removeprefix("/teams/name/")
                team = self.teams.get(name)
                if team is None:
                    return httpx.Response(404, json={})
                return httpx.Response(
                    200, json={k: team[k] for k in ("id", "name", "teamType", "users")}
                )
            if req.method == "PATCH" and path.startswith("/teams/"):
                team = self._by_id(path.removeprefix("/teams/"))
                assert req.headers["content-type"] == "application/json-patch+json"
                ops = json.loads(req.content)
                self.writes.append(("PATCH", team["name"], ops))
                for op in ops:
                    assert op["op"] == "add" and op["path"].startswith("/users/"), op
                    team["users"].append(op["value"]["id"])
                return httpx.Response(200, json={})
            if req.method == "DELETE" and path.startswith("/teams/"):
                _, _, tid, _, uid = path.split("/")
                team = self._by_id(tid)
                self.writes.append(("DELETE", team["name"], uid))
                if uid not in team["users"]:
                    return httpx.Response(404, json={})
                team["users"].remove(uid)
                return httpx.Response(200, json={})
            raise AssertionError(f"unexpected {req.method} {req.url.path}")

        return httpx.MockTransport(handler)

    def assert_only_membership_writes(self) -> None:
        """FR-005：只允许建档用户、团队 users 的 JSON Patch 与移出成员，绝不建团队或改团队属性。"""
        for method, path in self.requests:
            assert not (method in ("POST", "PUT") and path.startswith("/teams")), (method, path)
        for method, target, payload in self.writes:
            if method == "POST":
                assert target == "/users"
            elif method == "PATCH":
                assert all(op["path"].startswith(ALLOWED_TEAM_PATCH_PATHS) for op in payload)
            else:
                assert method == "DELETE"


class Skips:
    def __init__(self) -> None:
        self.calls: list[tuple[str | None, str]] = []

    def __call__(self, path: str | None, reason: str) -> None:
        self.calls.append((path, reason))


def client(om: FakeOM) -> OmUserSync:
    return OmUserSync(
        om_url="http://om:8585",
        token_url="http://kc/realms/r/protocol/openid-connect/token",
        client_id="contexture-bff",
        client_secret="secret",
        http=httpx.AsyncClient(transport=om.transport()),
    )


async def run(
    om: FakeOM,
    username: str,
    roles: list[str],
    groups: list[str] | None,
    skips: Skips | None = None,
) -> Skips:
    skips = skips or Skips()
    await client(om).sync(username, roles, groups, alias=ALIAS, on_skip=skips)
    om.assert_only_membership_writes()
    return skips


def base_teams(**extra: list[str]) -> dict[str, list[str]]:
    return {"admin": [], "ai-engineer": [], **extra}


# ---------- 005 行为保持（FR-002） ----------


async def test_creates_user_and_joins_teams_for_roles() -> None:
    om = FakeOM(users={}, teams=base_teams())
    await run(om, "newbie", ["ai-engineer", "default-roles-x", "business-user"], [])
    assert om.users["newbie"] == "id-newbie"
    create = next(w for w in om.writes if w[0] == "POST")
    assert create[2] == {"name": "newbie", "email": "newbie@contexture.local"}
    assert om.members() == {"admin": [], "ai-engineer": ["id-newbie"]}


async def test_removes_membership_when_role_revoked() -> None:
    om = FakeOM(users={"eng": "u1"}, teams={"admin": ["u1", "u2"], "ai-engineer": ["u1"]})
    await run(om, "eng", ["ai-engineer"], [])
    assert om.members() == {"admin": ["u2"], "ai-engineer": ["u1"]}


async def test_no_writes_when_already_consistent() -> None:
    om = FakeOM(users={"adm": "u9"}, teams={"admin": ["u9"], "ai-engineer": []})
    await run(om, "adm", ["admin"], [])
    assert om.writes == []


async def test_no_profile_when_nothing_to_join() -> None:
    om = FakeOM(users={}, teams=base_teams())
    await run(om, "visitor", ["business-user"], [])
    assert om.writes == [] and "visitor" not in om.users


async def test_om_unavailable_fails_login() -> None:
    om = FakeOM(users={}, teams=base_teams())
    om.down = True
    with pytest.raises(ContextureError) as exc:
        await client(om).sync("x", ["admin"], [], alias=ALIAS, on_skip=Skips())
    assert exc.value.code == "upstream.unavailable"


async def test_missing_function_team_fails_as_in_005() -> None:
    om = FakeOM(users={"adm": "u9"}, teams={"ai-engineer": []})
    with pytest.raises(ContextureError) as exc:
        await run(om, "adm", ["admin"], [])
    assert exc.value.code == "auth.om_provision_failed"


# ---------- 044 组织团队（FR-001、FR-003、FR-004、FR-006） ----------


async def test_first_login_with_groups_only_creates_profile_and_joins() -> None:
    om = FakeOM(users={}, teams=base_teams(**{QC_A: []}))
    skips = await run(om, "q1", [], ["/工厂/质检/QC-A"])
    assert om.members()[QC_A] == ["id-q1"]
    assert skips.calls == []


async def test_moving_between_groups_adds_and_removes() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: ["u1", "u2"], QC_B: []}))
    await run(om, "q1", [], ["/工厂/质检/QC-B"])
    assert om.members()[QC_A] == ["u2"]
    assert om.members()[QC_B] == ["u1"]
    assert ("DELETE", QC_A, "u1") in om.writes


async def test_chinese_and_space_names_are_looked_up_by_name() -> None:
    name = "demo-factory--t044-工厂--质检 甲班"
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{name: []}))
    await run(om, "q1", [], ["/t044-工厂/质检 甲班"])
    assert om.members()[name] == ["u1"]


async def test_missing_team_is_skipped_without_blocking() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: []}))
    skips = await run(om, "q1", ["ai-engineer"], ["/工厂/缺团队", "/工厂/质检/QC-A"])
    assert skips.calls == [("/工厂/缺团队", "team_missing")]
    assert om.members()[QC_A] == ["u1"]
    assert om.members()["ai-engineer"] == ["u1"]


async def test_non_group_team_is_skipped() -> None:
    dept = "demo-factory--工厂--质检"
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{dept: []}), types={dept: "Department"})
    skips = await run(om, "q1", [], ["/工厂/质检"])
    assert skips.calls == [("/工厂/质检", "team_not_group")]
    assert om.members()[dept] == []


async def test_invalid_group_name_is_skipped_without_om_call() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams())
    skips = await run(om, "q1", [], ["/工厂/a::b"])
    assert skips.calls == [("/工厂/a::b", "invalid_group_name")]
    assert not any(p.startswith("/teams/name/") for _, p in om.requests)


async def test_out_of_scope_teams_and_org_root_untouched() -> None:
    om = FakeOM(
        users={"q1": "u1"},
        teams=base_teams(**{"other-team": ["u1"], ALIAS: ["u1"], QC_A: ["u1"]}),
    )
    await run(om, "q1", [], [])
    assert om.members()["other-team"] == ["u1"]
    assert om.members()[ALIAS] == ["u1"]
    assert om.members()[QC_A] == []


async def test_missing_groups_claim_removes_org_teams_keeps_function_teams() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: ["u1"]}))
    skips = await run(om, "q1", ["admin"], None)
    assert skips.calls == [(None, "groups_claim_missing")]
    assert om.members()[QC_A] == []
    assert om.members()["admin"] == ["u1"]


async def test_repeated_sync_is_idempotent() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: [], QC_B: ["u1"]}))
    await run(om, "q1", ["admin"], ["/工厂/质检/QC-A"])
    before = len(om.writes)
    await run(om, "q1", ["admin"], ["/工厂/质检/QC-A"])
    assert len(om.writes) == before


async def test_concurrent_removal_404_counts_as_success() -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: ["u1"]}))
    # 读取到的成员关系里有 u1，但移出前已被并发移出
    original = om.transport()

    def racing(req: httpx.Request) -> httpx.Response:
        if req.method == "DELETE":
            om.teams[QC_A]["users"].clear()
        return original.handle_request(req)

    sync = OmUserSync(
        om_url="http://om:8585",
        token_url="http://kc/realms/r/protocol/openid-connect/token",
        client_id="contexture-bff",
        client_secret="secret",
        http=httpx.AsyncClient(transport=httpx.MockTransport(racing)),
    )
    await sync.sync("q1", [], [], alias=ALIAS, on_skip=Skips())
    assert om.members()[QC_A] == []


@pytest.mark.parametrize("status", [400, 403])
async def test_membership_write_failure_fails_login(status: int) -> None:
    om = FakeOM(users={"q1": "u1"}, teams=base_teams(**{QC_A: []}))
    om.fail_writes = status
    with pytest.raises(ContextureError) as exc:
        await run(om, "q1", [], ["/工厂/质检/QC-A"])
    assert exc.value.code == "auth.om_provision_failed"


async def test_concurrent_first_login_409_rereads_existing_user() -> None:
    """评审 PR #5：两个首次登录并发，后到的 POST /users 得 409 时应重读该用户，而不是登录失败。"""
    om = FakeOM(users={}, teams=base_teams(**{f"{ALIAS}--工厂--乙班": []}))
    om.race_create["newbie"] = ["ai-engineer"]
    await run(om, "newbie", ["ai-engineer"], ["/工厂/乙班"])
    assert om.members() == {
        "admin": [],
        "ai-engineer": ["id-other-request"],
        f"{ALIAS}--工厂--乙班": ["id-other-request"],
    }


def test_function_teams_unchanged() -> None:
    assert TEAMS == ("admin", "ai-engineer")
