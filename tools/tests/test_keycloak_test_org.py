"""044 T028（测试专用）：示例组织与测试账号的组织成员关系；幂等，只增不删。"""

import json
from typing import Any

import httpx
import pytest

from tools.keycloak_test_org import OUTSIDERS, ensure_test_org, member_usernames


class FakeKeycloak:
    def __init__(
        self,
        orgs: list[dict[str, Any]] | None = None,
        users: list[str] = (),  # type: ignore[assignment]
        enabled: bool = True,
    ) -> None:
        self.realm: dict[str, Any] = {
            "realm": "r",
            "enabled": True,
            "organizationsEnabled": enabled,
        }
        self.orgs = [dict(o, members=list(o.get("members", []))) for o in orgs or []]
        self.users = {name: f"uid-{name}" for name in users}
        self.writes: list[tuple[str, str, Any]] = []

    def transport(self) -> httpx.MockTransport:
        def handler(req: httpx.Request) -> httpx.Response:
            path = req.url.path.removeprefix("/admin/realms/r")
            if path == "":
                if req.method == "GET":
                    return httpx.Response(200, json=self.realm)
                body = json.loads(req.content)
                self.writes.append(("PUT", "realm", body))
                self.realm.update(body)
                return httpx.Response(204)
            if path.startswith("/organizations") and not self.realm["organizationsEnabled"]:
                return httpx.Response(404)  # 未开启时组织接口不可用（research R8）
            if req.method == "GET" and path == "/organizations":
                assert req.url.params["first"] == "0" and req.url.params["max"] == "100"
                return httpx.Response(
                    200, json=[{k: v for k, v in o.items() if k != "members"} for o in self.orgs]
                )
            if req.method == "POST" and path == "/organizations":
                body = json.loads(req.content)
                self.writes.append(("POST", path, body))
                org = {"id": f"org-{len(self.orgs)}", **body, "members": []}
                self.orgs.append(org)
                return httpx.Response(201, headers={"Location": f"{req.url}/{org['id']}"})
            if req.method == "GET" and path == "/users":
                assert req.url.params["exact"] == "true"
                name = req.url.params["username"]
                found = [{"id": self.users[name], "username": name}] if name in self.users else []
                return httpx.Response(200, json=found)
            if path.startswith("/organizations/") and path.endswith("/members"):
                org = next(o for o in self.orgs if o["id"] == path.split("/")[2])
                if req.method == "GET":
                    return httpx.Response(200, json=[{"id": uid} for uid in org["members"]])
                uid = json.loads(req.content)
                self.writes.append(("POST", path, uid))
                org["members"].append(uid)
                return httpx.Response(201)
            raise AssertionError(f"unexpected {req.method} {req.url}")

        return httpx.MockTransport(handler)

    def client(self) -> httpx.Client:
        return httpx.Client(base_url="http://kc/admin/realms/r", transport=self.transport())


def test_creates_org_and_adds_members() -> None:
    kc = FakeKeycloak(users=["admin1", "engineer1"])
    result = ensure_test_org(kc.client(), "demo-factory", ["admin1", "engineer1"])
    org = kc.orgs[0]
    assert (org["name"], org["alias"], org["enabled"]) == ("示例零部件厂", "demo-factory", True)
    assert org["members"] == ["uid-admin1", "uid-engineer1"]
    assert result == {"organization_created": 1, "members_added": 2, "members_existing": 0}


def test_rerun_writes_nothing() -> None:
    kc = FakeKeycloak(users=["admin1"])
    ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    before = len(kc.writes)
    result = ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    assert len(kc.writes) == before
    assert result == {"organization_created": 0, "members_added": 0, "members_existing": 1}


def test_matches_by_alias_not_name() -> None:
    kc = FakeKeycloak(
        orgs=[{"id": "o1", "name": "示例零部件厂", "alias": "other", "enabled": True}],
        users=["admin1"],
    )
    ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    assert [o["alias"] for o in kc.orgs] == ["other", "demo-factory"]
    assert kc.orgs[0]["members"] == []


def test_existing_org_is_reused() -> None:
    kc = FakeKeycloak(
        orgs=[{"id": "o1", "name": "x", "alias": "demo-factory", "enabled": True}],
        users=["admin1"],
    )
    result = ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    assert len(kc.orgs) == 1 and kc.orgs[0]["members"] == ["uid-admin1"]
    assert result["organization_created"] == 0


def test_missing_user_stops_before_membership_writes() -> None:
    kc = FakeKeycloak(users=["admin1"])
    with pytest.raises(SystemExit, match="engineer1"):
        ensure_test_org(kc.client(), "demo-factory", ["admin1", "engineer1"])
    assert all(w[1] in ("/organizations", "realm") for w in kc.writes)


def test_full_page_of_orgs_refuses_to_guess() -> None:
    kc = FakeKeycloak(
        orgs=[
            {"id": f"o{i}", "name": f"n{i}", "alias": f"a{i}", "enabled": True} for i in range(100)
        ]
    )
    with pytest.raises(SystemExit, match="100"):
        ensure_test_org(kc.client(), "demo-factory", [])
    assert kc.writes == []


def test_test_usernames_exclude_outsiders() -> None:
    names = member_usernames()
    assert {"admin1", "engineer1", "user1"} <= set(names)
    assert not set(OUTSIDERS) & set(names)


def test_enables_organizations_on_fresh_realm_first() -> None:
    """评审 PR #5：新建的 kind/lite 环境 realm 未开启 Organizations，须先开启再建组织。"""
    kc = FakeKeycloak(users=["admin1"], enabled=False)
    result = ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    assert kc.writes[0] == ("PUT", "realm", {"realm": "r", "organizationsEnabled": True})
    assert kc.orgs[0]["members"] == ["uid-admin1"]
    assert result["organization_created"] == 1


def test_already_enabled_realm_is_not_written() -> None:
    kc = FakeKeycloak(users=["admin1"])
    ensure_test_org(kc.client(), "demo-factory", ["admin1"])
    assert not any(w[0] == "PUT" for w in kc.writes)
