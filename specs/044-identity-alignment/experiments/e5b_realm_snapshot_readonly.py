"""044 E5b：共享 realm 的只读快照（E5 之后补做；只发 GET）。

输出 realm 设置（去掉密钥类字段）、browser 流程、客户端与客户端作用域、默认作用域，
以及管理事件是否开启与最近的管理事件，作为 E5 改动范围的事后核对与以后比对的基线。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e5b_realm_snapshot_readonly.py
"""

import json
from typing import Any

import httpx
from support.cluster import env, issuer

SECRETISH = ("secret", "password", "key", "credential", "smtp")


def client_token(client_id: str, secret: str) -> str:
    resp = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
        timeout=15,
    )
    resp.raise_for_status()
    return str(resp.json()["access_token"])


def get_only(request: httpx.Request) -> None:
    if request.method != "GET" and "/token" not in request.url.path:
        raise RuntimeError(f"只读脚本拒绝 {request.method} {request.url}")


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
        event_hooks={"request": [get_only]},
    )
    realm = kc.get("").json()
    snap: dict[str, Any] = {
        "realm": {
            k: v
            for k, v in sorted(realm.items())
            if not any(s in k.lower() for s in SECRETISH) and not isinstance(v, (list, dict))
        },
        "browser_flow": [
            {"level": s.get("level"), "name": s.get("displayName"), "req": s.get("requirement")}
            for s in kc.get("/authentication/flows/browser/executions").json()
        ],
        "clients": sorted(c["clientId"] for c in kc.get("/clients").json()),
        "client_scopes": sorted(s["name"] for s in kc.get("/client-scopes").json()),
        "default_default_scopes": sorted(
            s["name"] for s in kc.get("/default-default-client-scopes").json()
        ),
        "default_optional_scopes": sorted(
            s["name"] for s in kc.get("/default-optional-client-scopes").json()
        ),
        "organizations": [
            {"name": o.get("name"), "alias": o.get("alias"), "domains": o.get("domains")}
            for o in kc.get("/organizations").json()
        ],
    }
    events = kc.get("/admin-events", params={"max": 20})
    snap["admin_events"] = (
        [
            {
                "time": ev.get("time"),
                "operationType": ev.get("operationType"),
                "resourceType": ev.get("resourceType"),
                "resourcePath": ev.get("resourcePath"),
            }
            for ev in events.json()
        ]
        if events.status_code == 200
        else {"status": events.status_code}
    )
    print("SNAPSHOT_JSON " + json.dumps(snap, ensure_ascii=False))


if __name__ == "__main__":
    main()
