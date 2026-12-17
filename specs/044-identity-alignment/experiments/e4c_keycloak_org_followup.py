"""044 实测 E4c：E4 的三个补充问题（research.md R5.9），临时 Keycloak，不触碰共享环境。

a. 登录页改为“先输用户名”是由“realm 中存在组织”触发，还是由“用户是组织成员”触发；
b. 组织组成员映射器（oidc-organization-group-membership-mapper，
   含 addGroupRoleMappings）的声明形状；
c. 非成员请求 organization:<alias> 时的登录结果与声明。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e4c_keycloak_org_followup.py
"""

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

_spec = importlib.util.spec_from_file_location(
    "e4", Path(__file__).with_name("e4_keycloak_organizations.py")
)
assert _spec and _spec.loader  # noqa: S101 -- 实验脚本加载同目录模块
e4 = importlib.util.module_from_spec(_spec)
sys.modules["e4"] = e4
_spec.loader.exec_module(e4)

REALM = e4.REALM
OTHER = "t044-other"


def add_user(admin: Any, username: str, email: str) -> str:
    return e4.last_id(
        admin.http.post(
            f"/{REALM}/users",
            json={
                "username": username,
                "enabled": True,
                "email": email,
                "emailVerified": True,
                "firstName": "T044",
                "lastName": "User",
                "credentials": [{"type": "password", "value": e4.PASSWORD, "temporary": False}],
            },
        )
    )


def logins(env: Any, who: str) -> dict[str, Any]:
    e4.USER = who  # browser_login 读取模块级 USER
    return {
        "paperclip.code": e4.code_login(
            env, "paperclip", "paperclip-secret", e4.PAPERCLIP_REDIRECT, "openid"
        ),
        "bff.openid": e4.code_login(
            env, "contexture-bff", e4.BFF_SECRET, e4.BFF_REDIRECT, "openid"
        ),
        "bff.organization:t044-org": e4.code_login(
            env, "contexture-bff", e4.BFF_SECRET, e4.BFF_REDIRECT, "openid organization:t044-org"
        ),
    }


def main() -> None:
    with e4.keycloak() as env:
        admin = e4.Admin(env.base_url)
        admin.create_realm()
        e4.ok(admin.http.post(f"/{REALM}/clients", json=e4.PAPERCLIP))
        e4.import_config(env, e4.PUBLIC_URL)
        bff = admin.client("contexture-bff")
        member = add_user(admin, e4.USER, "t044-user@t044.example")
        add_user(admin, OTHER, "t044-other@elsewhere.example")
        realm = e4.ok(admin.http.get(f"/{REALM}")).json()
        e4.ok(admin.http.put(f"/{REALM}", json={**realm, "organizationsEnabled": True}))

        # a. 组织存在但没有成员；组织域名与两名用户都不同
        org = e4.last_id(
            admin.http.post(
                f"/{REALM}/organizations",
                json={
                    "name": "t044-org",
                    "alias": "t044-org",
                    "enabled": True,
                    "domains": [{"name": "t044-nomatch.example"}],
                },
            )
        )
        e4.record("a.org_exists_no_members.member_to_be", logins(env, "t044-user"))
        e4.record("a.org_exists_no_members.other", logins(env, OTHER))
        e4.ok(admin.http.post(f"/{REALM}/organizations/{org}/members", json=member))
        e4.record("a.after_member_added.member", logins(env, "t044-user"))
        e4.record("a.after_member_added.non_member", logins(env, OTHER))

        # b. 组织组与组织组成员映射器
        gid = e4.last_id(
            admin.http.post(f"/{REALM}/organizations/{org}/groups", json={"name": "t044-org-group"})
        )
        child = e4.last_id(
            admin.http.post(
                f"/{REALM}/organizations/{org}/groups/{gid}/children",
                json={"name": "t044-org-child"},
            )
        )
        e4.ok(admin.http.put(f"/{REALM}/organizations/{org}/groups/{child}/members/{member}"))
        role = e4.ok(admin.http.get(f"/{REALM}/roles/business-user")).json()
        e4.ok(
            admin.http.post(
                f"/{REALM}/organizations/{org}/groups/{child}/role-mappings/realm", json=[role]
            )
        )
        for flag in ("false", "true"):
            mapper = {
                "name": f"t044-org-groups-{flag}",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-organization-group-membership-mapper",
                "config": {
                    "access.token.claim": "true",
                    "id.token.claim": "false",
                    "addGroupRoleMappings": flag,
                },
            }
            resp = admin.http.post(
                f"/{REALM}/clients/{bff['id']}/protocol-mappers/models", json=mapper
            )
            e4.record(f"b.add_mapper.addGroupRoleMappings={flag}", e4.brief(resp))
            e4.USER = "t044-user"
            e4.record(
                f"b.tokens.addGroupRoleMappings={flag}",
                {
                    "bff.openid": e4.code_login(
                        env, "contexture-bff", e4.BFF_SECRET, e4.BFF_REDIRECT, "openid"
                    ),
                    "bff.organization:t044-org": e4.code_login(
                        env,
                        "contexture-bff",
                        e4.BFF_SECRET,
                        e4.BFF_REDIRECT,
                        "openid organization:t044-org",
                    ),
                },
            )
            if resp.status_code == 201:
                mid = resp.headers["location"].rsplit("/", 1)[-1]
                admin.http.delete(f"/{REALM}/clients/{bff['id']}/protocol-mappers/models/{mid}")
        # c. 非成员请求指定组织：见 a.after_member_added.non_member 的 bff.organization:t044-org
        print("EVIDENCE_JSON " + json.dumps(e4.EVIDENCE, ensure_ascii=False))


if __name__ == "__main__":
    main()
