"""044 E6：表级领域能否覆盖从服务继承的领域（夹具 F4、F5；org-draft §0.1）。

只建 t044- 实体：领域 t044-quality（及子域 t044-incoming）、兄弟领域 t044-quality-system、
服务 t044-svc（无连接、不采集）及其库、Schema、两张表。服务级领域设为 t044-quality；
表 1 改为子域，表 2 改为兄弟领域；再看搜索按 042 规则（term 或 prefix "D."）过滤的结果。
结束时按精确前缀列出、核对后逐个按名称删除。身份：工具箱 provisioner（OM 管理员）。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e6_table_domain_override.py
"""

import json
import time
from typing import Any

import httpx
from support.cluster import env, issuer

PREFIX = "t044-"
SVC = "t044-svc"
DOMAINS = ["t044-quality", "t044-quality-system"]
SUB = "t044-incoming"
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


def must(resp: httpx.Response) -> dict[str, Any]:
    if resp.status_code >= 300:
        raise RuntimeError(
            f"{resp.request.method} {resp.request.url} → {resp.status_code} {resp.text[:400]}"
        )
    return dict(resp.json()) if resp.content else {}


def domains_of(om: httpx.Client, fqn: str) -> list[dict[str, Any]]:
    body = must(om.get(f"/tables/name/{fqn}", params={"fields": "domains"}))
    return [
        {"fqn": d.get("fullyQualifiedName"), "inherited": d.get("inherited")}
        for d in body.get("domains") or []
    ]


def patch_domains(om: httpx.Client, fqn: str, domain_fqn: str) -> dict[str, Any]:
    table = must(om.get(f"/tables/name/{fqn}", params={"fields": "domains"}))
    domain = must(om.get(f"/domains/name/{domain_fqn}"))
    op = "replace" if table.get("domains") else "add"
    ops = [{"op": op, "path": "/domains", "value": [{"id": domain["id"], "type": "domain"}]}]
    resp = om.patch(
        f"/tables/{table['id']}",
        content=json.dumps(ops).encode(),
        headers={"Content-Type": "application/json-patch+json"},
    )
    return {"op": op, "status": resp.status_code, "body": resp.text[:300]}


def search(om: httpx.Client, domain_fqn: str) -> list[str]:
    """042 规则 §3 第 7 行：term(F, D) 或 prefix(F, "D.")。"""
    field = "domains.fullyQualifiedName"
    query = {
        "query": {
            "bool": {
                "must": [
                    {"prefix": {"fullyQualifiedName": f"{SVC}."}},
                    {
                        "bool": {
                            "should": [
                                {"term": {field: domain_fqn}},
                                {"prefix": {field: f"{domain_fqn}."}},
                            ]
                        }
                    },
                ]
            }
        }
    }
    resp = om.get(
        "/search/query",
        params={
            "q": "检验",
            "index": "table_search_index",
            "query_filter": json.dumps(query),
            "size": 50,
        },
    )
    hits = must(resp).get("hits", {}).get("hits", [])
    return sorted(h["_source"]["name"] for h in hits)


def listed(om: httpx.Client) -> dict[str, list[str]]:
    svcs = must(om.get("/services/databaseServices", params={"limit": 1000})).get("data", [])
    doms = must(om.get("/domains", params={"limit": 1000})).get("data", [])
    return {
        "services": sorted(s["name"] for s in svcs if str(s["name"]).startswith(PREFIX)),
        "domains": sorted(
            d["fullyQualifiedName"] for d in doms if str(d["name"]).startswith(PREFIX)
        ),
    }


def main() -> None:
    e = env()
    om = httpx.Client(
        base_url=f"http://openmetadata.{e['CTX_CLOUD_NAMESPACE']}:8585/api/v1",
        headers={
            "Authorization": "Bearer "
            + client_token(
                e["KEYCLOAK_PROVISIONER_CLIENT_ID"], e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"]
            )
        },
        timeout=30,
    )
    before = listed(om)
    record("t044.before", before)
    if before["services"] or before["domains"]:
        record("stopped", "已存在 t044- 对象，不继续")
        return
    created: dict[str, list[str]] = {"services": [], "domains": []}
    try:
        for name in DOMAINS:
            must(
                om.post(
                    "/domains",
                    json={
                        "name": name,
                        "domainType": "Aggregate",
                        "description": "044 实测，结束即删",
                    },
                )
            )
            created["domains"].append(name)
        must(
            om.post(
                "/domains",
                json={
                    "name": SUB,
                    "parent": "t044-quality",
                    "domainType": "Aggregate",
                    "description": "044 实测，结束即删",
                },
            )
        )
        created["domains"].insert(0, f"t044-quality.{SUB}")
        svc = om.post(
            "/services/databaseServices",
            json={
                "name": SVC,
                "serviceType": "Mysql",
                "description": "044 实测，结束即删",
                "connection": {
                    "config": {"type": "Mysql", "hostPort": "t044.invalid:3306", "username": "t044"}
                },
                "domains": ["t044-quality"],
            },
        )
        record("setup.service", {"status": svc.status_code, "body": svc.text[:300]})
        must(svc)
        created["services"].append(SVC)
        must(om.post("/databases", json={"name": "db", "service": SVC}))
        must(om.post("/databaseSchemas", json={"name": "sch", "database": f"{SVC}.db"}))
        for name, desc in (("t044_record", "检验单（实测）"), ("t044_item", "检验项（实测）")):
            must(
                om.post(
                    "/tables",
                    json={
                        "name": name,
                        "description": desc,
                        "databaseSchema": f"{SVC}.db.sch",
                        "columns": [{"name": "id", "dataType": "INT"}],
                    },
                )
            )
        rec, item = f"{SVC}.db.sch.t044_record", f"{SVC}.db.sch.t044_item"
        record("1.inherited", {"record": domains_of(om, rec), "item": domains_of(om, item)})
        record("2.record_to_subdomain", patch_domains(om, rec, f"t044-quality.{SUB}"))
        record("3.item_to_sibling", patch_domains(om, item, "t044-quality-system"))
        record("4.after", {"record": domains_of(om, rec), "item": domains_of(om, item)})
        time.sleep(5)  # 等搜索索引
        record(
            "5.search",
            {d: search(om, d) for d in ("t044-quality", "t044-quality-system")},
        )
    finally:
        cleanup(om, created)


def cleanup(om: httpx.Client, created: dict[str, list[str]]) -> None:
    found = listed(om)
    record("cleanup.created", created)
    record("cleanup.listed", found)
    if sorted(created["services"]) != found["services"] or sorted(created["domains"]) != sorted(
        found["domains"]
    ):
        record("cleanup.aborted", "列出的对象与创建的不一致，未删除，请人工核对")
        return
    for name in created["services"]:
        resp = om.delete(
            f"/services/databaseServices/name/{name}",
            params={"hardDelete": "true", "recursive": "true"},
        )
        record(f"cleanup.service.{name}", resp.status_code)
    for fqn in created["domains"]:  # 子域在前
        resp = om.delete(f"/domains/name/{fqn}", params={"hardDelete": "true"})
        record(f"cleanup.domain.{fqn}", resp.status_code)
    record("cleanup.leftovers", listed(om))


if __name__ == "__main__":
    main()
