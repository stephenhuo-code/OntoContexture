"""044 Q8：只读核对云端 OM 中 005 采集的数据库服务、库、Schema 与代表性表（org-draft.md Q7、Q8）。

只发 GET（客户端拒绝其他方法）；身份为 BFF 服务账号（OM 普通用户，经默认策略可查看全部资源），
不用管理员。
运行（云端工具箱内）：

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/q8_om_services_readonly.py
"""

import json
from datetime import UTC, datetime
from typing import Any

import httpx
from support.cluster import env, issuer


def read_only(request: httpx.Request) -> None:
    if request.method != "GET" and not str(request.url).startswith(issuer()):
        raise RuntimeError(f"只读核对拒绝 {request.method} {request.url}")


def main() -> None:
    e = env()
    token = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "contexture-bff",
            "client_secret": e["CONTEXTURE_BFF_CLIENT_SECRET"],
        },
        timeout=15,
    )
    token.raise_for_status()
    om = httpx.Client(
        base_url=f"http://openmetadata.{e['CTX_CLOUD_NAMESPACE']}:8585/api/v1",
        headers={"Authorization": f"Bearer {token.json()['access_token']}"},
        event_hooks={"request": [read_only]},
        timeout=30,
    )

    def get(path: str, **params: Any) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        after = None
        while True:
            q = {"limit": 1000, **params, **({"after": after} if after else {})}
            resp = om.get(path, params=q)
            resp.raise_for_status()
            body = resp.json()
            out += body.get("data", [])
            after = (body.get("paging") or {}).get("after")
            if not after:
                return out

    def domains(x: dict[str, Any]) -> list[str]:
        return [d.get("fullyQualifiedName", d.get("name")) for d in x.get("domains") or []]

    report: dict[str, Any] = {"checked_at": datetime.now(UTC).isoformat(timespec="seconds")}
    services = []
    for svc in get("/services/databaseServices", fields="domains,owners"):
        entry: dict[str, Any] = {
            "service": svc["fullyQualifiedName"],
            "serviceType": svc.get("serviceType"),
            "domains": domains(svc),
            "description": (svc.get("description") or "")[:80],
            "databases": [],
        }
        for db in get("/databases", service=svc["fullyQualifiedName"], fields="domains"):
            dbe: dict[str, Any] = {"database": db["fullyQualifiedName"], "domains": domains(db)}
            dbe["schemas"] = []
            for sc in get("/databaseSchemas", database=db["fullyQualifiedName"], fields="domains"):
                tables = get("/tables", databaseSchema=sc["fullyQualifiedName"], fields="domains")
                dbe["schemas"].append(
                    {
                        "schema": sc["fullyQualifiedName"],
                        "domains": domains(sc),
                        "table_count": len(tables),
                        "tables": sorted(t["name"] for t in tables),
                        "tables_with_domain": sorted(
                            f"{t['name']}→{','.join(domains(t))}" for t in tables if domains(t)
                        ),
                    }
                )
            entry["databases"].append(dbe)
        services.append(entry)
    report["databaseServices"] = services
    report["domains"] = [
        {"fqn": d["fullyQualifiedName"], "type": d.get("domainType")}
        for d in get("/domains", fields="")
    ]
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
