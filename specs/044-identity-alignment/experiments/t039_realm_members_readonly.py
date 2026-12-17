"""044 T039：共享 realm 用户、组与组织成员的只读快照（只发 GET），用于验收窗口前后比对。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/t039_realm_members_readonly.py
"""

import json
from typing import Any

import httpx
from e5b_realm_snapshot_readonly import client_token, get_only
from support.cluster import env


def walk(groups: list[dict[str, Any]], kc: httpx.Client) -> list[str]:
    paths: list[str] = []
    for g in groups:
        paths.append(g["path"])
        if g.get("subGroupCount"):
            children = kc.get(f"/groups/{g['id']}/children", params={"max": 1000}).json()
            paths += walk(children, kc)
    return paths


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
    users = kc.get("/users", params={"first": 0, "max": 1000, "briefRepresentation": "true"})
    orgs = kc.get("/organizations", params={"first": 0, "max": 100}).json()
    snap = {
        "users": sorted(u["username"] for u in users.json()),
        "groups": sorted(walk(kc.get("/groups", params={"max": 1000}).json(), kc)),
        "org_members": {
            o["alias"]: sorted(
                m["username"]
                for m in kc.get(
                    f"/organizations/{o['id']}/members", params={"first": 0, "max": 1000}
                ).json()
            )
            for o in orgs
        },
    }
    print("SNAPSHOT_JSON " + json.dumps(snap, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
