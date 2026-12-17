"""042 外壳 e2e 夹具（T055）：建立或撤除专用测试用户与两个 Persona。

用法：
    CTX_E2E_SHELL_PASSWORD=<口令> uv run python tests/e2e/shell_fixtures.py setup
    uv run python tests/e2e/shell_fixtures.py teardown

setup 在标准输出打印一行 JSON：{"username", "personas": [名称…], "domain": 顶层领域名或 null}。

共享环境规则（同 044 的 t044- 约定）：
- 只建、改、删以 ``t042-e2e-`` 开头的 Keycloak 用户、OM 用户与 OM Persona，以及这两个 Persona 的
  导航定制文档 ``persona.t042-e2e-*``；不改 engineer1、admin1 等既有账号，不改既有 Persona。
- 清理按精确名称逐个删除，不按前缀、通配符或 ID 批量删除。
- 口令只经环境变量传入、只在进程内存中，不打印、不落盘。
"""

import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from support.cluster import browser_session, env, exchange, port_forward, trusted_ca, user_token

USER = "t042-e2e-member"
PERSONAS = ("t042-e2e-a", "t042-e2e-b")
ORG_ALIAS = "demo-factory"
REALM_ROLE = "ai-engineer"


def _keycloak() -> httpx.Client:
    e = env()
    token = httpx.post(
        f"{e['KEYCLOAK_URL']}/realms/{e['KEYCLOAK_REALM']}/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": e["KEYCLOAK_PROVISIONER_CLIENT_ID"],
            "client_secret": e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"],
        },
        verify=trusted_ca(),
        timeout=15,
    )
    token.raise_for_status()
    return httpx.Client(
        base_url=f"{e['KEYCLOAK_URL']}/admin/realms/{e['KEYCLOAK_REALM']}",
        headers={"Authorization": f"Bearer {token.json()['access_token']}"},
        verify=trusted_ca(),
        timeout=15,
    )


def _om(url: str) -> httpx.Client:
    # 与 om_cleanup.py 相同：以 admin1（OM 管理员）身份；OM 规定只有管理员能建 Persona
    token = exchange(user_token("admin1", "admin1"), "contexture-openmetadata")
    return httpx.Client(
        base_url=f"{url}/api/v1",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )


def _kc_user_id(kc: httpx.Client) -> str | None:
    found = kc.get("/users", params={"username": USER, "exact": "true"}).json()
    return str(found[0]["id"]) if found else None


def _check(resp: httpx.Response, *ok: int) -> httpx.Response:
    if resp.status_code not in ok:
        raise SystemExit(
            f"{resp.request.method} {resp.request.url.path} -> {resp.status_code} {resp.text[:300]}"
        )
    return resp


def setup() -> dict[str, Any]:
    password = os.environ["CTX_E2E_SHELL_PASSWORD"]
    teardown()  # 上次中断留下的同名对象先按精确名称撤除，保证从“无默认、无定制”开始
    kc = _keycloak()
    _check(
        kc.post(
            "/users",
            json={
                "username": USER,
                "enabled": True,
                "email": f"{USER}@contexture.local",
                "emailVerified": True,
                "firstName": "t042",
                "lastName": "e2e",
                "credentials": [{"type": "password", "value": password, "temporary": False}],
            },
        ),
        201,
    )
    uid = _kc_user_id(kc)
    role = _check(kc.get(f"/roles/{REALM_ROLE}"), 200).json()
    _check(kc.post(f"/users/{uid}/role-mappings/realm", json=[role]), 204)
    orgs = _check(kc.get("/organizations", params={"first": 0, "max": 100}), 200).json()
    org = next((o for o in orgs if o.get("alias") == ORG_ALIAS), None)
    if org is not None:  # 未启用组织的环境（本地 make up）无需加入
        _check(kc.post(f"/organizations/{org['id']}/members", json=uid), 201)
    browser_session(USER, password).close()  # 首次登录：由 044 身份同步建立 OM 用户
    with port_forward("svc/openmetadata", 8585) as url:
        om = _om(url)
        member = _check(om.get(f"/users/name/{USER}"), 200).json()
        for name in PERSONAS:
            _check(
                om.post(
                    "/personas",
                    json={
                        "name": name,
                        "description": "042 e2e 夹具，测试结束即删",
                        "users": [member["id"]],  # CreatePersona.users 为用户 ID 列表
                    },
                ),
                201,
            )
        domains = _check(om.get("/domains", params={"limit": 100}), 200).json().get("data", [])
        top = sorted(
            (d.get("displayName") or d["name"] for d in domains if not d.get("parent")),
        )
    return {"username": USER, "personas": list(PERSONAS), "domain": top[0] if top else None}


def teardown() -> None:
    with port_forward("svc/openmetadata", 8585) as url:
        om = _om(url)
        for name in PERSONAS:
            doc = om.get(f"/docStore/name/{quote(f'persona.{name}', safe='.')}")
            if doc.status_code == 200:
                _check(om.delete(f"/docStore/{doc.json()['id']}"), 200)
            persona = om.get(f"/personas/name/{quote(name, safe='')}")
            if persona.status_code == 200:
                _check(
                    om.delete(f"/personas/{persona.json()['id']}", params={"hardDelete": "true"}),
                    200,
                )
        user = om.get(f"/users/name/{USER}")
        if user.status_code == 200:
            _check(om.delete(f"/users/{user.json()['id']}", params={"hardDelete": "true"}), 200)
    kc = _keycloak()
    uid = _kc_user_id(kc)
    if uid:  # 删除用户即解除组织与角色关系
        _check(kc.delete(f"/users/{uid}"), 204)


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "setup":
        print(json.dumps(setup(), ensure_ascii=False))
    elif action == "teardown":
        teardown()
    else:
        raise SystemExit("用法：shell_fixtures.py setup|teardown")
