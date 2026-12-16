"""044 实测 E4：Keycloak Organizations（research.md R5.9）。

临时 Keycloak 26.8.0（Testcontainers），导入织境配置后逐项核对：
1. 开启 realm Organizations 前后，Paperclip 式客户端的登录页与流程是否变化；
2. 组织声明的形状（请求 / 不请求组织作用域；映射器选项）；
3. 用户属于两个组织时的声明形状；
4. 组织级组（含子组）与组角色在令牌中的位置；
5. 各令牌 aud 是否变化；
6. keycloak-config-cli 能否导入组织、组织成员与组织级组。
不触碰共享环境。接口路径无文档依据的步骤只记录状态码与响应，不中断。
运行（云端工具箱内，需 Docker）：

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e4_keycloak_organizations.py
"""

import base64
import hashlib
import json
import re
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
from support.keycloak import (
    BFF_SECRET,
    CONFIG_CLI_IMAGE,
    REALM,
    Admin,
    KeycloakEnv,
    import_config,
    import_env,
    jwt_claims,
    keycloak,
)
from testcontainers.core.container import DockerContainer

PUBLIC_URL = "http://localhost:8080"
BFF_REDIRECT = f"{PUBLIC_URL}/bff/v1/auth/callback"
PAPERCLIP_REDIRECT = "https://paperclip.example/cb"
SHOWN = ("azp", "aud", "scope", "groups", "roles", "realm_access", "organization")
PAPERCLIP: dict[str, Any] = {
    "clientId": "paperclip",
    "publicClient": False,
    "secret": "paperclip-secret",
    "standardFlowEnabled": True,
    "directAccessGrantsEnabled": True,
    "redirectUris": ["https://paperclip.example/*"],
}
USER, PASSWORD = "t044-user", "t044-user"
EVIDENCE: dict[str, Any] = {}


def record(key: str, value: Any) -> None:
    EVIDENCE[key] = value
    print(f"[{key}] {json.dumps(value, ensure_ascii=False)}", flush=True)


def ok(resp: httpx.Response) -> httpx.Response:
    if resp.status_code >= 300:
        raise RuntimeError(
            f"{resp.request.method} {resp.request.url} → {resp.status_code} {resp.text}"
        )
    return resp


def brief(resp: httpx.Response) -> dict[str, Any]:
    """无文档依据的接口：只记录结果，不中断。"""
    body: Any = resp.text[:400]
    if resp.headers.get("content-type", "").startswith("application/json") and resp.content:
        body = resp.json()
    return {"status": resp.status_code, "location": resp.headers.get("location"), "body": body}


def last_id(resp: httpx.Response) -> str:
    return ok(resp).headers["location"].rsplit("/", 1)[-1]


def shown(token: str) -> dict[str, Any]:
    claims = jwt_claims(token)
    return {k: claims[k] for k in SHOWN if k in claims}


def login_page(env: KeycloakEnv, client_id: str, redirect: str) -> dict[str, Any]:
    """登录页的表单结构：动作路径与输入框名称（不含会话参数）。"""
    query = httpx.QueryParams(
        client_id=client_id, response_type="code", scope="openid", redirect_uri=redirect
    )
    with httpx.Client(follow_redirects=False) as http:
        page = http.get(f"{env.oidc}/auth?{query}")
    action = re.search(r'action="([^"]+)"', page.text)
    return {
        "status": page.status_code,
        "action_path": urlparse(action.group(1).replace("&amp;", "&")).path if action else None,
        "inputs": sorted(set(re.findall(r'<input[^>]*name="([^"]+)"', page.text))),
    }


def page_info(resp: httpx.Response) -> dict[str, Any]:
    text = resp.text
    feedback = re.findall(r'(?s)class="[^"]*(?:alert|feedback|error)[^"]*"[^>]*>(.*?)</', text)
    return {
        "status": resp.status_code,
        "inputs": sorted(set(re.findall(r'<input[^>]*name="([^"]+)"', text))),
        "feedback": [re.sub(r"\s+", " ", f).strip()[:200] for f in feedback][:3],
        "location": resp.headers.get("location"),
    }


def browser_login(
    env: KeycloakEnv, client_id: str, secret: str, redirect: str, scope: str
) -> tuple[list[dict[str, Any]], str | None]:
    """授权码 + PKCE 浏览器登录，逐页填写用户名、密码（支持先输用户名的多步流程），记录每一页。"""
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    query = httpx.QueryParams(
        client_id=client_id,
        response_type="code",
        scope=scope,
        redirect_uri=redirect,
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    steps: list[dict[str, Any]] = []
    with httpx.Client(follow_redirects=False) as http:
        resp = http.get(f"{env.oidc}/auth?{query}")
        for _ in range(4):
            for cookie in http.cookies.jar:
                cookie.secure = False
            info = page_info(resp)
            steps.append(info)
            if resp.status_code == 302:
                break
            action = re.search(r'action="([^"]+)"', resp.text)
            if resp.status_code != 200 or not action:
                return steps, None
            data = {}
            if "username" in info["inputs"]:
                data["username"] = USER
            if "password" in info["inputs"]:
                data["password"] = PASSWORD
            resp = http.post(action.group(1).replace("&amp;", "&"), data=data)
    location = resp.headers.get("location", "")
    code = parse_qs(urlparse(location).query).get("code")
    if resp.status_code != 302 or not code:
        return steps, None
    tokens = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "authorization_code",
            "code": code[0],
            "redirect_uri": redirect,
            "code_verifier": verifier,
            "client_id": client_id,
            "client_secret": secret,
        },
    )
    if tokens.status_code != 200:
        steps.append({"token_error": tokens.status_code, "body": tokens.text[:300]})
        return steps, None
    return steps, str(tokens.json()["access_token"])


def code_login(env: KeycloakEnv, client_id: str, secret: str, redirect: str, scope: str) -> Any:
    steps, token = browser_login(env, client_id, secret, redirect, scope)
    pages = [{k: v for k, v in st.items() if k != "location"} for st in steps]
    return {"pages": pages, **(shown(token) if token else {"login": "failed"})}


def bff_login(env: KeycloakEnv, scope: str) -> Any:
    return code_login(env, "contexture-bff", BFF_SECRET, BFF_REDIRECT, scope)


def paperclip_password(env: KeycloakEnv) -> Any:
    resp = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "password",
            "client_id": "paperclip",
            "client_secret": "paperclip-secret",
            "username": USER,
            "password": PASSWORD,
            "scope": "openid",
        },
    )
    return shown(resp.json()["access_token"]) if resp.status_code == 200 else brief(resp)


def exchanged(env: KeycloakEnv, scope: str) -> Any:
    first = bff_login_raw(env, scope)
    if first is None:
        return "login failed"
    resp = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "client_id": "contexture-bff",
            "client_secret": BFF_SECRET,
            "subject_token": first,
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": "contexture-openmetadata",
        },
    )
    return shown(resp.json()["access_token"]) if resp.status_code == 200 else brief(resp)


def bff_login_raw(env: KeycloakEnv, scope: str) -> str | None:
    return browser_login(env, "contexture-bff", BFF_SECRET, BFF_REDIRECT, scope)[1]


def browser_flow(admin: Admin) -> list[dict[str, Any]]:
    steps = ok(admin.http.get(f"/{REALM}/authentication/flows/browser/executions")).json()
    return [
        {"level": s.get("level"), "name": s.get("displayName"), "req": s.get("requirement")}
        for s in steps
    ]


def token_set(env: KeycloakEnv) -> dict[str, Any]:
    return {
        "bff.openid": bff_login(env, "openid"),
        "bff.openid+organization": bff_login(env, "openid organization"),
        "bff.openid+organization:*": bff_login(env, "openid organization:*"),
        "exchanged.openid+organization": exchanged(env, "openid organization"),
        "paperclip.password": paperclip_password(env),
        "paperclip.code": code_login(
            env, "paperclip", "paperclip-secret", PAPERCLIP_REDIRECT, "openid"
        ),
    }


def server_mappers(env: KeycloakEnv, admin: Admin) -> list[dict[str, Any]]:
    info = ok(admin.http.get(f"{env.base_url}/admin/serverinfo")).json()
    types = info.get("protocolMapperTypes", {}).get("openid-connect", [])
    return [
        {
            "id": t["id"],
            "name": t.get("name"),
            "properties": [
                {"name": p["name"], "type": p.get("type"), "default": p.get("defaultValue")}
                for p in t.get("properties", [])
            ],
        }
        for t in types
        if "organization" in t["id"].lower() or "organization" in str(t.get("name", "")).lower()
    ]


def scope_by_name(admin: Admin, name: str) -> dict[str, Any] | None:
    for scope in ok(admin.http.get(f"/{REALM}/client-scopes")).json():
        if scope["name"] == name:
            return dict(scope)
    return None


def main() -> None:
    with keycloak() as env:
        admin = Admin(env.base_url)
        admin.create_realm()
        ok(admin.http.post(f"/{REALM}/clients", json=PAPERCLIP))
        import_config(env, PUBLIC_URL)
        bff = admin.client("contexture-bff")
        # 与 E1 相同的组成员映射器（G1：完整路径），只加在 contexture-bff
        ok(
            admin.http.post(
                f"/{REALM}/clients/{bff['id']}/protocol-mappers/models",
                json={
                    "name": "t044-groups",
                    "protocol": "openid-connect",
                    "protocolMapper": "oidc-group-membership-mapper",
                    "config": {
                        "claim.name": "groups",
                        "full.path": "true",
                        "access.token.claim": "true",
                        "id.token.claim": "false",
                    },
                },
            )
        )
        uid = last_id(
            admin.http.post(
                f"/{REALM}/users",
                json={
                    "username": USER,
                    "enabled": True,
                    "email": f"{USER}@t044.example",
                    "emailVerified": True,
                    "firstName": "T044",
                    "lastName": "User",
                    "credentials": [{"type": "password", "value": PASSWORD, "temporary": False}],
                },
            )
        )
        realm_group = last_id(
            admin.http.post(f"/{REALM}/groups", json={"name": "t044-realm-group"})
        )
        ok(admin.http.put(f"/{REALM}/users/{uid}/groups/{realm_group}"))

        # 1. 开启前
        realm = ok(admin.http.get(f"/{REALM}")).json()
        record("1.before.organizationsEnabled", realm.get("organizationsEnabled"))
        record("1.before.organization_scope", scope_by_name(admin, "organization"))
        record("1.before.browser_flow", browser_flow(admin))
        record("1.before.login_page.paperclip", login_page(env, "paperclip", PAPERCLIP_REDIRECT))
        record("1.before.login_page.bff", login_page(env, "contexture-bff", BFF_REDIRECT))
        record(
            "1.before.paperclip.code",
            code_login(env, "paperclip", "paperclip-secret", PAPERCLIP_REDIRECT, "openid"),
        )
        record("1.before.tokens", token_set(env))
        record("mapper_types.organization", server_mappers(env, admin))

        # 开启 realm Organizations（只在临时 Keycloak）
        ok(admin.http.put(f"/{REALM}", json={**realm, "organizationsEnabled": True}))
        record(
            "1.after.organizationsEnabled",
            ok(admin.http.get(f"/{REALM}")).json().get("organizationsEnabled"),
        )
        record("1.after.browser_flow", browser_flow(admin))
        record("1.after.login_page.paperclip", login_page(env, "paperclip", PAPERCLIP_REDIRECT))
        record("1.after.login_page.bff", login_page(env, "contexture-bff", BFF_REDIRECT))
        record(
            "1.after.paperclip.code",
            code_login(env, "paperclip", "paperclip-secret", PAPERCLIP_REDIRECT, "openid"),
        )
        record("1.after.tokens_no_org", token_set(env))

        # 2. 一个组织
        scope = scope_by_name(admin, "organization")
        record("2.organization_scope", scope)
        bff_scopes = {
            "default": ok(
                admin.http.get(f"/{REALM}/clients/{bff['id']}/default-client-scopes")
            ).json(),
            "optional": ok(
                admin.http.get(f"/{REALM}/clients/{bff['id']}/optional-client-scopes")
            ).json(),
        }
        record("2.bff_scopes_before", {k: [s["name"] for s in v] for k, v in bff_scopes.items()})
        org1 = last_id(
            admin.http.post(
                f"/{REALM}/organizations",
                json={
                    "name": "t044-org",
                    "alias": "t044-org",
                    "enabled": True,
                    "attributes": {"ctx.example": ["value"]},
                    "domains": [{"name": "t044.example"}],
                },
            )
        )
        record(
            "2.org_member_add",
            brief(admin.http.post(f"/{REALM}/organizations/{org1}/members", json=uid)),
        )
        record("2.org_get", ok(admin.http.get(f"/{REALM}/organizations/{org1}")).json())
        if scope and scope["name"] not in [
            s["name"] for s in bff_scopes["default"] + bff_scopes["optional"]
        ]:
            record(
                "2.bff_add_optional_org_scope",
                admin.http.put(
                    f"/{REALM}/clients/{bff['id']}/optional-client-scopes/{scope['id']}"
                ).status_code,
            )
        record("2.tokens_one_org.default_mapper", token_set(env))
        if scope:
            mappers = ok(
                admin.http.get(f"/{REALM}/client-scopes/{scope['id']}/protocol-mappers/models")
            ).json()
            record("2.org_scope_mappers", mappers)
            for m in mappers:
                if m.get("protocolMapper") == "oidc-organization-membership-mapper":
                    variant = {
                        **m,
                        "config": {
                            **m["config"],
                            "addOrganizationId": "true",
                            "addOrganizationAttributes": "true",
                        },
                    }
                    record(
                        "2.mapper_variant_update",
                        admin.http.put(
                            f"/{REALM}/client-scopes/{scope['id']}/protocol-mappers/models/{m['id']}",
                            json=variant,
                        ).status_code,
                    )
            record("2.tokens_one_org.id_and_attributes", token_set(env))

        # 3. 两个组织
        org2 = last_id(
            admin.http.post(
                f"/{REALM}/organizations",
                json={
                    "name": "t044-org2",
                    "alias": "t044-org2",
                    "enabled": True,
                    "domains": [{"name": "t044-2.example"}],
                },
            )
        )
        ok(admin.http.post(f"/{REALM}/organizations/{org2}/members", json=uid))
        record("3.tokens_two_orgs", token_set(env))
        record("3.bff.organization:t044-org", bff_login(env, "openid organization:t044-org"))

        # 4. 组织级组（26.6 新增；接口路径无文档依据，逐项记录）
        og = admin.http.post(
            f"/{REALM}/organizations/{org1}/groups", json={"name": "t044-org-group"}
        )
        record("4.org_group_create", brief(og))
        if og.status_code == 201:
            gid = og.headers["location"].rsplit("/", 1)[-1]
            child = admin.http.post(
                f"/{REALM}/organizations/{org1}/groups/{gid}/children",
                json={"name": "t044-org-child"},
            )
            record("4.org_group_child_create", brief(child))
            target = (
                child.headers["location"].rsplit("/", 1)[-1] if child.status_code == 201 else gid
            )
            record(
                "4.org_groups_list", brief(admin.http.get(f"/{REALM}/organizations/{org1}/groups"))
            )
            record(
                "4.realm_groups_list_includes_org_groups",
                [g["name"] for g in ok(admin.http.get(f"/{REALM}/groups")).json()],
            )
            record(
                "4.org_group_member_add.org_api",
                brief(
                    admin.http.put(f"/{REALM}/organizations/{org1}/groups/{target}/members/{uid}")
                ),
            )
            record(
                "4.org_group_member_add.user_api",
                brief(admin.http.put(f"/{REALM}/users/{uid}/groups/{target}")),
            )
            record("4.user_groups", brief(admin.http.get(f"/{REALM}/users/{uid}/groups")))
            role = ok(admin.http.get(f"/{REALM}/roles/business-user")).json()
            record(
                "4.org_group_realm_role",
                brief(
                    admin.http.post(f"/{REALM}/groups/{target}/role-mappings/realm", json=[role])
                ),
            )
            record(
                "4.org_group_realm_role.org_api",
                brief(
                    admin.http.post(
                        f"/{REALM}/organizations/{org1}/groups/{target}/role-mappings/realm",
                        json=[role],
                    )
                ),
            )
            record("4.tokens_org_groups.default", token_set(env))
            if scope:
                for m in ok(
                    admin.http.get(f"/{REALM}/client-scopes/{scope['id']}/protocol-mappers/models")
                ).json():
                    if m.get("protocolMapper") == "oidc-organization-membership-mapper":
                        flags = {
                            p["name"]: "true"
                            for t in server_mappers(env, admin)
                            if t["id"] == m["protocolMapper"]
                            for p in t["properties"]
                            if p["type"] == "boolean"
                        }
                        record("4.mapper_all_flags", flags)
                        record(
                            "4.mapper_all_flags_update",
                            admin.http.put(
                                f"/{REALM}/client-scopes/{scope['id']}/protocol-mappers/models/{m['id']}",
                                json={**m, "config": {**m["config"], **flags}},
                            ).status_code,
                        )
                record("4.tokens_org_groups.all_flags", token_set(env))

        # 6. keycloak-config-cli 导入组织（另建 realm，只在临时 Keycloak）
        record("6.config_cli_import", config_cli_import(env, admin))
        print("EVIDENCE_JSON " + json.dumps(EVIDENCE, ensure_ascii=False))


IMPORT_REALM = "t044-import"
IMPORT_YAML = f"""realm: {IMPORT_REALM}
enabled: true
organizationsEnabled: true
users:
  - username: t044-imported
    enabled: true
    email: t044-imported@t044.example
groups:
  - name: t044-realm-group
organizations:
  - name: t044-org
    alias: t044-org
    enabled: true
    domains:
      - name: t044.example
    members:
      - username: t044-imported
"""


def config_cli_import(env: KeycloakEnv, admin: Admin) -> dict[str, Any]:
    with TemporaryDirectory(prefix="t044-cli-") as temporary:
        Path(temporary).chmod(0o755)  # config-cli 容器以非 root 用户读取
        Path(temporary, "t044.yaml").write_text(IMPORT_YAML, encoding="utf-8")
        Path(temporary, "t044.yaml").chmod(0o644)
        cli = (
            DockerContainer(CONFIG_CLI_IMAGE)
            .with_network(env.network)
            .with_volume_mapping(temporary, "/config", "ro")
            .with_env("KEYCLOAK_URL", "http://keycloak:8080")
            .with_env("KEYCLOAK_USER", "admin")
            .with_env("KEYCLOAK_PASSWORD", "admin")
            .with_env("IMPORT_FILES_LOCATIONS", "/config/*.yaml")
        )
        for key, value in import_env().items():
            cli = cli.with_env(key, value)
        with cli:
            result = cli.get_wrapped_container().wait(timeout=180)
            logs = cli.get_wrapped_container().logs().decode()
    out: dict[str, Any] = {
        "exit": result["StatusCode"],
        "log_tail": [line for line in logs.splitlines() if "rror" in line or "rganization" in line][
            -15:
        ],
    }
    realm = admin.http.get(f"/{IMPORT_REALM}")
    out["realm_status"] = realm.status_code
    if realm.status_code == 200:
        out["organizationsEnabled"] = realm.json().get("organizationsEnabled")
        orgs = admin.http.get(f"/{IMPORT_REALM}/organizations")
        out["organizations"] = brief(orgs)
        if orgs.status_code == 200 and orgs.json():
            oid = orgs.json()[0]["id"]
            out["members"] = [
                m.get("username")
                for m in admin.http.get(f"/{IMPORT_REALM}/organizations/{oid}/members").json()
            ]
    return out


if __name__ == "__main__":
    main()
