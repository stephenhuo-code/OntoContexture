"""044 E5：在共享 realm 开启 Organizations 并建示例组织（负责人 2026-12-16 在 044 会话中直接决定）。

只做两件事：realm `organizationsEnabled = true`；建组织“示例零部件厂”（alias `demo-factory`，
取值见 org-draft §0）。不加成员，不改其他 realm、客户端或映射器设置。幂等：已开启、已存在则跳过。
回滚：按 alias 删除组织，再把 `organizationsEnabled` 改回 false。
运行（云端工具箱内，凭证由 toolbox-env 注入）：

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e5_enable_organizations.py
"""

import base64
import hashlib
import json
import re
import secrets
from typing import Any

import httpx
from support.cluster import env, issuer

ORG = {"name": "示例零部件厂", "alias": "demo-factory", "enabled": True}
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


def login_page_inputs() -> dict[str, Any]:
    """contexture-bff 登录首页的输入框（只 GET，不提交）。"""
    e = env()
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    query = httpx.QueryParams(
        client_id="contexture-bff",
        response_type="code",
        scope="openid",
        redirect_uri=f"{e['CTX_E2E_BASE_URL'].rstrip('/')}/bff/v1/auth/callback",
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    page = httpx.get(f"{issuer()}/protocol/openid-connect/auth?{query}", timeout=15)
    return {
        "status": page.status_code,
        "inputs": sorted(set(re.findall(r'<input[^>]*name="([^"]+)"', page.text))),
    }


def state(kc: httpx.Client) -> dict[str, Any]:
    realm = kc.get("")
    realm.raise_for_status()
    orgs = kc.get("/organizations")
    return {
        "organizationsEnabled": realm.json().get("organizationsEnabled"),
        "organizations": [{"name": o.get("name"), "alias": o.get("alias")} for o in orgs.json()]
        if orgs.status_code == 200
        else {"status": orgs.status_code, "body": orgs.text[:200]},
        "login_page.contexture-bff": login_page_inputs(),
    }


def main() -> None:
    e = env()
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
    before = state(kc)
    record("before", before)
    if before["organizationsEnabled"] is not True:
        resp = kc.put("", json={"realm": e["KEYCLOAK_REALM"], "organizationsEnabled": True})
        record("enable", resp.status_code)
        resp.raise_for_status()
    existing = kc.get("/organizations", params={"max": 1000}).json()
    if any(o.get("alias") == ORG["alias"] for o in existing):
        record("create_org", "已存在，跳过")
    else:
        resp = kc.post("/organizations", json=ORG)
        if resp.status_code == 400 and "domain" in resp.text.lower():
            record("create_org.without_domain", {"status": 400, "body": resp.text[:300]})
            resp = kc.post(
                "/organizations", json={**ORG, "domains": [{"name": "demo-factory.local"}]}
            )
        record("create_org", {"status": resp.status_code, "body": resp.text[:300]})
        resp.raise_for_status()
    record("after", state(kc))


if __name__ == "__main__":
    main()
