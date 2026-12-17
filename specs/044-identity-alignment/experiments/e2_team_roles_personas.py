"""044 实测 E2：机制 A（团队默认角色）与 Persona 继承（research.md R3）。

在共享环境只建 t044- 前缀的实体（负责人 2026-12-16 批准），结束时全部删除，不改全局配置。
运行（云端工具箱内，凭证由 toolbox-env 注入）：

    PYTHONPATH=tests uv run python \
      specs/044-identity-alignment/experiments/e2_team_roles_personas.py
"""

import json
import secrets
import time
from typing import Any

import httpx
from support.cluster import env, exchange, issuer, user_token

PREFIX = "t044-"
USER = "t044-user"
ROLE = "ContextureSourceManager"  # 005 已有角色：databaseService 的 Create 可作为是否继承的探针
EVIDENCE: dict[str, Any] = {}


def record(key: str, value: Any) -> None:
    EVIDENCE[key] = value
    print(f"[{key}] {json.dumps(value, ensure_ascii=False)}", flush=True)


def client_token(client_id: str, secret: str) -> str:
    resp = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
        timeout=15,
    )
    resp.raise_for_status()
    return str(resp.json()["access_token"])


def om(token: str) -> httpx.Client:
    e = env()
    return httpx.Client(
        base_url=f"http://openmetadata.{e['CTX_CLOUD_NAMESPACE']}:8585/api/v1",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )


def must(resp: httpx.Response) -> dict[str, Any]:
    if resp.status_code >= 300:
        raise RuntimeError(
            f"{resp.request.method} {resp.request.url} → {resp.status_code} {resp.text}"
        )
    return dict(resp.json()) if resp.content else {}


def patch_team_users(sa: httpx.Client, team: dict[str, Any], uid: str, add: bool) -> int:
    body = must(sa.get(f"/teams/{team['id']}", params={"fields": "users"}))
    members = [str(u["id"]) for u in body.get("users") or []]
    if add:
        ops = [{"op": "add", "path": "/users/0", "value": {"id": uid, "type": "user"}}]
    else:
        ops = [{"op": "remove", "path": f"/users/{members.index(uid)}"}]
    resp = sa.patch(
        f"/teams/{team['id']}",
        content=json.dumps(ops).encode(),
        headers={"Content-Type": "application/json-patch+json"},
    )
    return resp.status_code


def can_create_service(user: httpx.Client) -> str:
    perms = must(user.get("/permissions/databaseService"))
    for p in perms.get("permissions") or []:
        if p.get("operation") == "Create":
            return str(p.get("access"))
    return "missing"


def snapshot_user(user: httpx.Client) -> dict[str, Any]:
    me = must(
        user.get(
            "/users/loggedInUser",
            params={
                "fields": "roles,teams,personas,defaultPersona,inheritedRoles,inheritedPersonas"
            },
        )
    )
    names = lambda key: sorted(r["name"] for r in me.get(key) or [])  # noqa: E731
    return {
        "teams": names("teams"),
        "roles": names("roles"),
        "inheritedRoles": names("inheritedRoles"),
        "personas": names("personas"),
        "inheritedPersonas": names("inheritedPersonas"),
        "defaultPersona": (me.get("defaultPersona") or {}).get("name"),
        "databaseService.Create": can_create_service(user),
    }


def persona_reads(user: httpx.Client, personas: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, p in personas.items():
        by_name = user.get(f"/personas/name/{name}/context", params={"format": "json"})
        me = user.get(
            "/personas/me/context",
            params={"format": "json"},
            headers={"X-OpenMetadata-Persona": str(p["id"])},
        )
        out[name] = {
            "name/{fqn}/context": by_name.status_code,
            "me/context with header": me.status_code,
            "me/context persona": (me.json().get("persona") or {}).get("name")
            if me.status_code == 200
            and me.headers.get("content-type", "").startswith("application/json")
            else me.text[:200],
        }
    return out


def main() -> None:
    e = env()
    admin = om(
        client_token(e["KEYCLOAK_PROVISIONER_CLIENT_ID"], e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"])
    )
    sa = om(client_token("contexture-bff", e["CONTEXTURE_BFF_CLIENT_SECRET"]))
    kc = httpx.Client(
        base_url=f"{e['KEYCLOAK_URL']}/admin/realms/{e['KEYCLOAK_REALM']}",
        headers={
            "Authorization": "Bearer "
            + client_token(
                e["KEYCLOAK_PROVISIONER_CLIENT_ID"], e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"]
            )
        },
        timeout=30,
    )
    password = secrets.token_urlsafe(18)
    # 只记名称：清理时先按精确前缀列出，与此清单一致才逐个按名称删除（协调会话约束 1）
    created: dict[str, list[str]] = {"teams": [], "personas": [], "om_users": [], "kc_users": []}
    before = shared_snapshot(admin)
    record("shared.before", before)
    try:
        # Persona 与团队：管理员建（OM 规定只有管理员能给团队设默认角色与默认 Persona）
        personas = {}
        for name in ("t044-persona-a", "t044-persona-b"):
            personas[name] = must(
                admin.post("/personas", json={"name": name, "description": "044 实测，结束即删"})
            )
            created["personas"].append(name)
        role = must(admin.get(f"/roles/name/{ROLE}"))
        dept = must(admin.post("/teams", json={"name": "t044-dept", "teamType": "Department"}))
        created["teams"].append("t044-dept")
        group_a = must(
            admin.post(
                "/teams",
                json={
                    "name": "t044-group-a",
                    "teamType": "Group",
                    "parents": [dept["id"]],
                    "defaultRoles": [role["id"]],
                    "defaultPersona": personas["t044-persona-a"]["id"],
                },
            )
        )
        created["teams"].insert(0, "t044-group-a")
        group_b = must(
            admin.post(
                "/teams",
                json={
                    "name": "t044-group-b",
                    "teamType": "Group",
                    "parents": [dept["id"]],
                    "defaultPersona": personas["t044-persona-b"]["id"],
                },
            )
        )
        created["teams"].insert(0, "t044-group-b")
        # Keycloak 测试用户（共享 realm，负责人批准，结束即删）
        resp = kc.post(
            "/users",
            json={
                "username": USER,
                "enabled": True,
                "email": f"{USER}@contexture.local",
                "emailVerified": True,
                "firstName": "T044",
                "lastName": "User",
                "credentials": [{"type": "password", "value": password, "temporary": False}],
            },
        )
        if resp.status_code != 201:
            raise RuntimeError(f"建 Keycloak 用户失败 {resp.status_code} {resp.text}")
        created["kc_users"].append(USER)
        # 与 BFF 一致：服务账号建档
        om_user = must(sa.post("/users", json={"name": USER, "email": f"{USER}@contexture.local"}))
        created["om_users"].append(USER)
        uid = om_user["id"]
        record("setup.created_user_roles_by_sa", [r["name"] for r in om_user.get("roles") or []])

        user = om(exchange(user_token(USER, password), audience="contexture-openmetadata"))
        record("0.before_join", snapshot_user(user))

        # 1. 服务账号以 EditUsers 加入带默认角色 / 默认 Persona 的 Group
        record("1.sa_add_group_a", patch_team_users(sa, group_a, uid, add=True))
        record("1.sa_add_group_b", patch_team_users(sa, group_b, uid, add=True))
        # 2. 立即读取
        t0 = time.monotonic()
        record("2.after_join_immediate", snapshot_user(user))
        record("2.persona_reads", persona_reads(user, personas))
        # 3. 移出 group_a，观察权限多久消失
        record("3.sa_remove_group_a", patch_team_users(sa, group_a, uid, add=False))
        for i in range(12):
            snap = snapshot_user(user)
            if snap["databaseService.Create"] != "allow" or i == 11:
                record(
                    "3.after_remove",
                    {**snap, "seconds": round(time.monotonic() - t0, 1), "polls": i + 1},
                )
                break
            time.sleep(5)
        record("3.persona_reads_after_remove", persona_reads(user, personas))
    finally:
        cleanup(admin, kc, created)
        after = shared_snapshot(admin)
        record("shared.after", after)
        record("shared.unchanged", before == after)


def listed(admin: httpx.Client, kc: httpx.Client) -> dict[str, list[str]]:
    """按精确前缀列出共享环境中的 t044- 对象。"""

    def names(path: str) -> list[str]:
        data = must(admin.get(path, params={"limit": 1000})).get("data", [])
        return sorted(x["name"] for x in data if str(x["name"]).startswith(PREFIX))

    return {
        "teams": names("/teams"),
        "personas": names("/personas"),
        "om_users": [USER] if admin.get(f"/users/name/{USER}").status_code == 200 else [],
        "kc_users": sorted(
            u["username"]
            for u in kc.get("/users", params={"search": PREFIX, "max": 1000}).json()
            if str(u["username"]).startswith(PREFIX)
        ),
    }


def cleanup(admin: httpx.Client, kc: httpx.Client, created: dict[str, list[str]]) -> None:
    found = listed(admin, kc)
    record("cleanup.created", created)
    record("cleanup.listed", found)
    if any(sorted(created[k]) != found[k] for k in created):
        record("cleanup.aborted", "按前缀列出的对象与本次创建的不一致，未删除任何对象，请人工核对")
        return
    for name in created["om_users"]:
        resp = admin.delete(f"/users/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.om_user.{name}", resp.status_code)
    for name in created["teams"]:  # 先删 Group 再删 Department
        resp = admin.delete(f"/teams/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.team.{name}", resp.status_code)
    for name in created["personas"]:
        resp = admin.delete(f"/personas/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.persona.{name}", resp.status_code)
    for name in created["kc_users"]:
        exact = kc.get("/users", params={"username": name, "exact": "true"}).json()
        if len(exact) == 1 and exact[0]["username"] == name:
            record(f"cleanup.kc_user.{name}", kc.delete(f"/users/{exact[0]['id']}").status_code)
        else:
            record(f"cleanup.kc_user.{name}", f"未删除：精确查询得到 {len(exact)} 个")
    record("cleanup.leftovers", listed(admin, kc))


def shared_snapshot(admin: httpx.Client) -> dict[str, Any]:
    """共享账号与团队的快照（协调会话约束 2）：只读。"""
    snap: dict[str, Any] = {}
    for team in ("admin", "ai-engineer"):
        body = must(admin.get(f"/teams/name/{team}", params={"fields": "defaultRoles"}))
        snap[f"team.{team}.defaultRoles"] = sorted(
            r["name"] for r in body.get("defaultRoles") or []
        )
    for name in ("admin1", "engineer1", "user1"):
        resp = admin.get(f"/users/name/{name}", params={"fields": "roles,teams"})
        if resp.status_code == 404:
            snap[f"user.{name}"] = "absent"
            continue
        body = must(resp)
        snap[f"user.{name}"] = {
            "isAdmin": body.get("isAdmin"),
            "roles": sorted(r["name"] for r in body.get("roles") or []),
            "teams": sorted(r["name"] for r in body.get("teams") or []),
        }
    return snap


if __name__ == "__main__":
    main()
