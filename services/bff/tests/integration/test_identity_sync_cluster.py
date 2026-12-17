"""044 US1 集群集成（-m cluster，☁ 验收窗口运行；T020）。

经真实 Keycloak + BFF 登录，核对 OM 团队成员关系随 Keycloak 组变化
（spec US1 场景 1、2、4、5；SC-001、SC-002、SC-004、SC-006），
并实测中文、空格团队名的按名读取（research R13 待实测项）。

共享环境规则（tasks.md）：只建、改、删 ``t044-`` 开头的 Keycloak 组与用户、
``demo-factory--t044-`` 开头的 OM 团队，以及 OM 用户 ``t044-member``、团队 ``t044-outside``；
组织根 ``demo-factory`` 不由测试创建，不存在则跳过。
清理时按创建清单的精确名称逐个删除，不按通配符或 ID 批量删除。
测试密码只在进程内存中，不打印、不落盘。
"""

import secrets
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tests"))
from support.cluster import (
    APP_URL,
    browser_session,
    env,
    issuer,
    keycloak_login,
    port_forward,
    trusted_ca,
)

pytestmark = pytest.mark.cluster

ALIAS = "demo-factory"
USER = "t044-member"
KC_ROOT = "t044-工厂"
KC_CHILDREN = ("质检 甲班", "乙班", "缺团队")
DEPT = f"{ALIAS}--{KC_ROOT}"
TEAM_A = f"{DEPT}--质检 甲班"
TEAM_B = f"{DEPT}--乙班"
OUTSIDE = "t044-outside"


def _provisioner_token() -> str:
    e = env()
    resp = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": e["KEYCLOAK_PROVISIONER_CLIENT_ID"],
            "client_secret": e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"],
        },
        verify=trusted_ca(),
        timeout=15,
    )
    resp.raise_for_status()
    return str(resp.json()["access_token"])


class Keycloak:
    def __init__(self) -> None:
        e = env()
        self.http = httpx.Client(
            base_url=f"{e['KEYCLOAK_URL']}/admin/realms/{e['KEYCLOAK_REALM']}",
            headers={"Authorization": f"Bearer {_provisioner_token()}"},
            verify=trusted_ca(),
            timeout=15,
        )
        self.created_groups: list[str] = []  # 组 ID，按创建顺序
        self.user_id: str | None = None

    def group(self, name: str, parent: str | None = None) -> str:
        url = f"/groups/{parent}/children" if parent else "/groups"
        resp = self.http.post(url, json={"name": name})
        assert resp.status_code == 201, resp.text
        gid = resp.headers["location"].rsplit("/", 1)[1]
        self.created_groups.append(gid)
        return gid

    def create_user(self, password: str) -> str:
        resp = self.http.post(
            "/users",
            json={
                "username": USER,
                "enabled": True,
                "email": f"{USER}@contexture.local",
                "emailVerified": True,
                "firstName": "t044",
                "lastName": "member",
                "credentials": [{"type": "password", "value": password, "temporary": False}],
            },
        )
        assert resp.status_code == 201, resp.status_code
        self.user_id = resp.headers["location"].rsplit("/", 1)[1]
        return self.user_id

    def join(self, gid: str) -> None:
        assert self.http.put(f"/users/{self.user_id}/groups/{gid}").status_code == 204

    def leave(self, gid: str) -> None:
        assert self.http.delete(f"/users/{self.user_id}/groups/{gid}").status_code == 204

    def join_org(self) -> None:
        orgs = self.http.get("/organizations", params={"first": 0, "max": 100}).json()
        org = next((o for o in orgs if o.get("alias") == ALIAS), None)
        if org is None:
            pytest.skip(f"Keycloak 中没有组织 {ALIAS}（make cloud-seed 未执行）")
        resp = self.http.post(f"/organizations/{org['id']}/members", json=self.user_id)
        assert resp.status_code == 201, resp.status_code

    def cleanup(self) -> None:
        if self.user_id:  # 删除用户即解除组织与组的成员关系
            self.http.delete(f"/users/{self.user_id}")
        for gid in reversed(self.created_groups):
            if self.http.get(f"/groups/{gid}").status_code == 200:
                self.http.delete(f"/groups/{gid}")


class OpenMetadata:
    def __init__(self, url: str) -> None:
        self.http = httpx.Client(
            base_url=f"{url}/api/v1",
            headers={"Authorization": f"Bearer {_provisioner_token()}"},
            timeout=30,
        )
        self.created: list[str] = []  # 团队名，按创建顺序

    def team(self, name: str) -> dict[str, Any] | None:
        resp = self.http.get(f"/teams/name/{quote(name, safe='')}")
        return resp.json() if resp.status_code == 200 else None

    def create_team(self, name: str, team_type: str, parent: str | None) -> str:
        body: dict[str, Any] = {"name": name, "displayName": name.rsplit("--", 1)[-1]}
        body["teamType"] = team_type
        if parent:
            body["parents"] = [parent]
        resp = self.http.post("/teams", json=body)
        assert resp.status_code == 201, resp.text
        self.created.append(name)
        return str(resp.json()["id"])

    def teams_of(self, username: str) -> set[str]:
        resp = self.http.get(f"/users/name/{username}", params={"fields": "teams"})
        assert resp.status_code == 200, resp.text
        return {t["name"] for t in resp.json().get("teams") or []}

    def add(self, team: str, username: str) -> None:
        uid = self.http.get(f"/users/name/{username}").json()["id"]
        tid = self.team(team)["id"]  # type: ignore[index]
        ops = [{"op": "add", "path": "/users/0", "value": {"id": uid, "type": "user"}}]
        resp = self.http.patch(
            f"/teams/{tid}", json=ops, headers={"Content-Type": "application/json-patch+json"}
        )
        assert resp.status_code == 200, resp.text

    def cleanup(self) -> None:
        for name in reversed(self.created):
            team = self.team(name)
            if team is not None:
                self.http.delete(
                    f"/teams/{team['id']}", params={"hardDelete": "true", "recursive": "false"}
                )
        user = self.http.get(f"/users/name/{USER}")
        if user.status_code == 200:
            self.http.delete(f"/users/{user.json()['id']}", params={"hardDelete": "true"})


@pytest.fixture
def world() -> Iterator[tuple[Keycloak, OpenMetadata, str, dict[str, str]]]:
    with port_forward("svc/openmetadata", 8585) as url:
        om = OpenMetadata(url)
        root = om.team(ALIAS)
        if root is None:
            pytest.skip(f"OM 组织根 {ALIAS} 未预建（另行初始化特性或管理员；tasks T039 第 0 步）")
        for name in (DEPT, TEAM_A, TEAM_B, OUTSIDE):
            assert om.team(name) is None, f"测试对象 {name} 已存在，先人工核对后再运行"
        kc = Keycloak()
        password = secrets.token_urlsafe(24)
        try:
            dept = om.create_team(DEPT, "Department", str(root["id"]))
            om.create_team(TEAM_A, "Group", dept)
            om.create_team(TEAM_B, "Group", dept)
            om.create_team(OUTSIDE, "Group", None)
            kroot = kc.group(KC_ROOT)
            groups = {name: kc.group(name, kroot) for name in KC_CHILDREN}
            kc.create_user(password)
            kc.join_org()
            yield kc, om, password, groups
        finally:
            kc.cleanup()
            om.cleanup()


def test_membership_follows_keycloak_groups(
    world: tuple[Keycloak, OpenMetadata, str, dict[str, str]],
) -> None:
    kc, om, password, groups = world
    kc.join(groups["质检 甲班"])
    kc.join(groups["缺团队"])  # OM 中没有对应团队：跳过，不阻断登录（SC-004）

    browser_session(USER, password).close()
    teams = om.teams_of(USER)
    assert TEAM_A in teams  # 中文与空格的团队名按名读取正常
    assert TEAM_B not in teams

    om.add(OUTSIDE, USER)  # 范围外团队（SC-006）
    kc.leave(groups["质检 甲班"])
    kc.join(groups["乙班"])
    browser_session(USER, password).close()
    teams = om.teams_of(USER)
    assert TEAM_B in teams and TEAM_A not in teams  # SC-002
    assert OUTSIDE in teams


def test_outsider_is_rejected_and_never_provisioned() -> None:
    """044 T035：非组织成员 outsider1（test-users，测试专用）被拒绝，OM 中不建档。只读。"""
    app = httpx.Client(base_url=APP_URL, follow_redirects=False, timeout=30)
    with app:
        resp = app.get("/bff/v1/auth/login", params={"return_to": "/"})
        callback = keycloak_login(resp.headers["location"], "outsider1", "outsider1")
        done = app.get(callback.removeprefix(APP_URL))
        assert done.status_code == 303
        assert "reason=not_member" in done.headers["location"]
    with port_forward("svc/openmetadata", 8585) as url:
        om = OpenMetadata(url)
        assert om.http.get("/users/name/outsider1").status_code == 404
