"""044 实测 E1：Keycloak 令牌形状（research.md R3）。

在临时 Keycloak（Testcontainers）中导入织境配置，另加实验用组、组角色与映射器，
输出各类令牌的相关声明作为证据。
不触碰共享 realm。运行（云端工具箱内，需 Docker）：

    PYTHONPATH=tests uv run python specs/044-identity-alignment/experiments/e1_keycloak_tokens.py
"""

import json
from typing import Any

import httpx
from support.keycloak import (
    BFF_SECRET,
    REALM,
    Admin,
    KeycloakEnv,
    import_config,
    jwt_claims,
    keycloak,
    login,
)

PUBLIC_URL = "http://localhost:8080"
REDIRECT_URI = f"{PUBLIC_URL}/bff/v1/auth/callback"
SHOWN = ("azp", "aud", "sub", "preferred_username", "groups", "roles", "realm_access")
PAPERCLIP: dict[str, Any] = {
    "clientId": "paperclip",
    "publicClient": False,
    "secret": "paperclip-secret",
    "standardFlowEnabled": True,
    "directAccessGrantsEnabled": True,
    "redirectUris": ["https://paperclip.example/*"],
}


def shown(token: str) -> dict[str, Any]:
    claims = jwt_claims(token)
    return {k: claims[k] for k in SHOWN if k in claims}


def ok(resp: httpx.Response) -> httpx.Response:
    if resp.status_code >= 300:
        raise RuntimeError(f"{resp.status_code} {resp.text}")
    return resp


def make_group(admin: Admin, path: list[str]) -> str:
    """按路径逐级建组，返回末级组 id。"""
    parent: str | None = None
    for name in path:
        url = f"/{REALM}/groups" if parent is None else f"/{REALM}/groups/{parent}/children"
        existing = [g for g in admin.http.get(url).json() if g["name"] == name]
        if existing:
            parent = str(existing[0]["id"])
            continue
        resp = ok(admin.http.post(url, json={"name": name}))
        parent = resp.headers["location"].rsplit("/", 1)[-1]
    if parent is None:
        raise RuntimeError("空路径")
    return parent


def setup(admin: Admin) -> None:
    line_crew = make_group(admin, ["t044-factory", "t044-line1", "t044-L1-A"])
    position = make_group(admin, ["t044-position", "t044-quality-engineer"])
    # 组上绑 realm 角色：核对成员令牌是否继承
    role = ok(admin.http.get(f"/{REALM}/roles/business-user")).json()
    ok(admin.http.post(f"/{REALM}/groups/{line_crew}/role-mappings/realm", json=[role]))
    # 实验用 client 角色，模拟 OM 角色名（机制 B 需令牌中出现 OM 角色原名）
    bff = admin.client("contexture-bff")
    ok(admin.http.post(f"/{REALM}/clients/{bff['id']}/roles", json={"name": "t044-OmRole"}))
    client_role = ok(admin.http.get(f"/{REALM}/clients/{bff['id']}/roles/t044-OmRole")).json()
    ok(
        admin.http.post(
            f"/{REALM}/groups/{position}/role-mappings/clients/{bff['id']}", json=[client_role]
        )
    )
    # 映射器只加在 contexture-bff 上
    for mapper in (
        {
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
        {
            "name": "t044-roles",
            "protocol": "openid-connect",
            "protocolMapper": "oidc-usermodel-realm-role-mapper",
            "config": {
                "claim.name": "roles",
                "multivalued": "true",
                "access.token.claim": "true",
                "id.token.claim": "false",
            },
        },
        {
            "name": "t044-client-roles",
            "protocol": "openid-connect",
            "protocolMapper": "oidc-usermodel-client-role-mapper",
            "config": {
                "claim.name": "roles",
                "multivalued": "true",
                "usermodel.clientRoleMapping.clientId": "contexture-bff",
                "access.token.claim": "true",
                "id.token.claim": "false",
            },
        },
    ):
        ok(admin.http.post(f"/{REALM}/clients/{bff['id']}/protocol-mappers/models", json=mapper))
    user = {
        "username": "t044-user",
        "enabled": True,
        "email": "t044-user@contexture.local",
        "emailVerified": True,
        "firstName": "T044",
        "lastName": "User",
        "credentials": [{"type": "password", "value": "t044-user", "temporary": False}],
    }
    uid = ok(admin.http.post(f"/{REALM}/users", json=user)).headers["location"].rsplit("/", 1)[-1]
    for gid in (line_crew, position):
        ok(admin.http.put(f"/{REALM}/users/{uid}/groups/{gid}"))


def run(env: KeycloakEnv, admin: Admin) -> dict[str, Any]:
    evidence: dict[str, Any] = {}
    login_token = str(login(env, "t044-user", "t044-user", REDIRECT_URI)["access_token"])
    evidence["1-2_login_contexture-bff"] = shown(login_token)
    exchanged = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "client_id": "contexture-bff",
            "client_secret": BFF_SECRET,
            "subject_token": login_token,
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": "contexture-openmetadata",
        },
    )
    evidence["4_exchanged_to_openmetadata"] = (
        shown(exchanged.json()["access_token"])
        if exchanged.status_code == 200
        else {"error": exchanged.status_code, "body": exchanged.text}
    )
    sa = ok(
        httpx.post(
            f"{env.oidc}/token",
            data={
                "grant_type": "client_credentials",
                "client_id": "contexture-bff",
                "client_secret": BFF_SECRET,
            },
        )
    )
    evidence["5_service_account_contexture-bff"] = shown(sa.json()["access_token"])
    other = ok(
        httpx.post(
            f"{env.oidc}/token",
            data={
                "grant_type": "password",
                "client_id": "paperclip",
                "client_secret": "paperclip-secret",
                "username": "t044-user",
                "password": "t044-user",
                "scope": "openid",
            },
        )
    )
    evidence["3_other_client_paperclip"] = shown(other.json()["access_token"])
    return evidence


def main() -> None:
    with keycloak() as env:
        admin = Admin(env.base_url)
        admin.create_realm()
        ok(admin.http.post(f"/{REALM}/clients", json=PAPERCLIP))
        import_config(env, PUBLIC_URL)
        setup(admin)
        print(json.dumps(run(env, admin), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
