"""044 实测 E4b：非管理员持 team Create 时，能否在负责人子树内建团队并设自己为负责人。

依据 research.md R5.5；替身身份实测，BFF 实际授权以 plan 中的最小权限为准。

BFF 服务账号现无 team Create；为不改共享角色，以替身身份 t044-user 代表 BFF：
只给它一个 t044- 角色（team Create），其余权限与 BFF 一样来自 OM 默认策略。
在共享环境只建 t044- 前缀的实体，结束时按精确前缀列出、核对后逐个按名称删除；前后快照。
须经主协调会话批准后运行（云端工具箱内，凭证由 toolbox-env 注入）：

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e4b_team_owner_subtree.py
"""

import json
import secrets
from typing import Any

import httpx
from support.cluster import env, exchange, issuer, user_token

PREFIX = "t044-"
USER = "t044-user"
BFF_USER = "service-account-contexture-bff"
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


def outcome(resp: httpx.Response) -> dict[str, Any]:
    body = resp.json() if resp.content and resp.status_code < 300 else resp.text[:300]
    if isinstance(body, dict):
        body = {
            "name": body.get("name"),
            "teamType": body.get("teamType"),
            "owners": sorted(o["name"] for o in body.get("owners") or []),
            "parents": sorted(p["name"] for p in body.get("parents") or []),
        }
    return {"status": resp.status_code, "body": body}


def owner_ref(user: dict[str, Any]) -> list[dict[str, str]]:
    return [{"id": str(user["id"]), "type": "user"}]


def team_by_name(admin: httpx.Client, name: str) -> dict[str, Any]:
    return must(admin.get(f"/teams/name/{name}", params={"fields": "owners,parents,users"}))


def create_team(
    client: httpx.Client, created: list[str], name: str, body: dict[str, Any]
) -> httpx.Response:
    resp = client.post("/teams", json={"name": name, **body})
    if resp.status_code < 300:
        created.insert(0, name)  # 子团队在前，删除时先删子团队
    return resp


def main() -> None:
    e = env()
    admin = om(
        client_token(e["KEYCLOAK_PROVISIONER_CLIENT_ID"], e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"])
    )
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
    created: dict[str, list[str]] = {
        "teams": [],
        "roles": [],
        "policies": [],
        "om_users": [],
        "kc_users": [],
    }
    before = shared_snapshot(admin)
    record("shared.before", before)
    try:
        must(
            admin.post(
                "/policies",
                json={
                    "name": "t044-policy",
                    "description": "044 实测，结束即删",
                    "rules": [
                        {
                            "name": "t044-team-create",
                            "resources": ["team"],
                            "operations": ["Create"],
                            "effect": "allow",
                        }
                    ],
                },
            )
        )
        created["policies"].append("t044-policy")
        role = must(
            admin.post(
                "/roles",
                json={
                    "name": "t044-role",
                    "description": "044 实测，结束即删",
                    "policies": ["t044-policy"],
                },
            )
        )
        created["roles"].append("t044-role")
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
        om_user = must(
            admin.post(
                "/users",
                json={"name": USER, "email": f"{USER}@contexture.local", "roles": [role["id"]]},
            )
        )
        created["om_users"].append(USER)
        record("setup.user_roles", [r["name"] for r in om_user.get("roles") or []])

        # 管理员建组织根（O2：BusinessUnit，负责人 = 替身）与一个无负责人的对照团队
        root = must(
            create_team(
                admin,
                created["teams"],
                "t044-root",
                {"teamType": "BusinessUnit", "owners": owner_ref(om_user)},
            )
        )
        foreign = must(
            create_team(admin, created["teams"], "t044-foreign", {"teamType": "BusinessUnit"})
        )
        record(
            "setup.root", outcome(admin.get("/teams/name/t044-root", params={"fields": "owners"}))
        )

        user = om(exchange(user_token(USER, password), audience="contexture-openmetadata"))
        # 1. 子树内建团队并设自己为负责人
        dept = create_team(
            user,
            created["teams"],
            "t044-dept",
            {"teamType": "Department", "parents": [root["id"]], "owners": owner_ref(om_user)},
        )
        record("1.create_dept_under_root_owner_self", outcome(dept))
        if dept.status_code < 300:
            leaf = create_team(
                user,
                created["teams"],
                "t044-leaf",
                {"teamType": "Group", "parents": [dept.json()["id"]], "owners": owner_ref(om_user)},
            )
            record("1.create_leaf_under_dept_owner_self", outcome(leaf))
            noowner = create_team(
                user,
                created["teams"],
                "t044-leaf-noowner",
                {"teamType": "Group", "parents": [dept.json()["id"]]},
            )
            record("1.create_leaf_without_owner", outcome(noowner))
        # 1b. 不挂上级（落在 Organization 根下）
        record(
            "1.create_without_parent",
            outcome(create_team(user, created["teams"], "t044-orphan", {"teamType": "Group"})),
        )
        # 2. 子树外：挂到无负责人的对照团队下
        record(
            "2.create_under_foreign",
            outcome(
                create_team(
                    user,
                    created["teams"],
                    "t044-outside",
                    {"teamType": "Group", "parents": [foreign["id"]], "owners": owner_ref(om_user)},
                )
            ),
        )
        # 3. 负责人对自己团队的成员与默认角色
        if "t044-leaf" in created["teams"]:
            leaf_body = team_by_name(admin, "t044-leaf")
            ops = [
                {"op": "add", "path": "/users/0", "value": {"id": om_user["id"], "type": "user"}}
            ]
            resp = user.patch(
                f"/teams/{leaf_body['id']}",
                content=json.dumps(ops).encode(),
                headers={"Content-Type": "application/json-patch+json"},
            )
            record("3.owner_patch_users", resp.status_code)
            any_role = must(admin.get("/roles/name/DataConsumer"))
            ops = [
                {
                    "op": "add",
                    "path": "/defaultRoles",
                    "value": [{"id": any_role["id"], "type": "role"}],
                }
            ]
            resp = user.patch(
                f"/teams/{leaf_body['id']}",
                content=json.dumps(ops).encode(),
                headers={"Content-Type": "application/json-patch+json"},
            )
            record(
                "3.owner_patch_defaultRoles", {"status": resp.status_code, "body": resp.text[:300]}
            )
        record(
            "final.teams",
            {
                name: outcome(admin.get(f"/teams/name/{name}", params={"fields": "owners,parents"}))
                for name in created["teams"]
            },
        )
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
        "roles": names("/roles"),
        "policies": names("/policies"),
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
    for name in created["teams"]:  # 子团队在前
        resp = admin.delete(f"/teams/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.team.{name}", resp.status_code)
    for name in created["roles"]:
        resp = admin.delete(f"/roles/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.role.{name}", resp.status_code)
    for name in created["policies"]:
        resp = admin.delete(f"/policies/name/{name}", params={"hardDelete": "true"})
        record(f"cleanup.policy.{name}", resp.status_code)
    for name in created["kc_users"]:
        exact = kc.get("/users", params={"username": name, "exact": "true"}).json()
        if len(exact) == 1 and exact[0]["username"] == name:
            record(f"cleanup.kc_user.{name}", kc.delete(f"/users/{exact[0]['id']}").status_code)
        else:
            record(f"cleanup.kc_user.{name}", f"未删除：精确查询得到 {len(exact)} 个")
    record("cleanup.leftovers", listed(admin, kc))


def shared_snapshot(admin: httpx.Client) -> dict[str, Any]:
    """共享账号与团队的快照（只读），比 E2 多 BFF 服务账号的角色。"""
    snap: dict[str, Any] = {}
    for team in ("admin", "ai-engineer"):
        body = must(admin.get(f"/teams/name/{team}", params={"fields": "defaultRoles"}))
        snap[f"team.{team}.defaultRoles"] = sorted(
            r["name"] for r in body.get("defaultRoles") or []
        )
    for name in ("admin1", "engineer1", "user1", BFF_USER):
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
    for role in ("ContextureUserProvisioner", "ContextureSourceManager"):
        body = must(admin.get(f"/roles/name/{role}", params={"fields": "policies"}))
        snap[f"role.{role}.policies"] = sorted(p["name"] for p in body.get("policies") or [])
    return snap


if __name__ == "__main__":
    main()
