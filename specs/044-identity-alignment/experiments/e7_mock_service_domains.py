"""044 E7：按示例配置方案甲给三个 mock-* 服务设领域（主协调会话 2026-12-16 确认）。

新建领域 production（生产）、quality（质量），类型 Source-aligned；mock-mes → production，
mock-qms、mock-dw → quality（服务级，表继承）。不动 ctx031-mes、devtest-*，不建示例子域。
身份：工具箱 provisioner（OM 管理员）。已存在则停止，不覆盖。
回滚：从三个服务的 domains 中移除，再按精确名称硬删除两个领域。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/e7_mock_service_domains.py
"""

import json
import sys
from typing import Any

import httpx
from support.cluster import env, issuer

DOMAINS = {"production": "生产", "quality": "质量"}
SERVICES = {"mock-mes": "production", "mock-qms": "quality", "mock-dw": "quality"}


def record(key: str, value: Any) -> None:
    print(f"[{key}] {json.dumps(value, ensure_ascii=False)}", flush=True)


def client_token(client_id: str, secret: str) -> str:
    resp = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
        timeout=15,
    )
    resp.raise_for_status()
    return str(resp.json()["access_token"])


def must(key: str, resp: httpx.Response) -> dict[str, Any]:
    if resp.status_code >= 300:
        record(key, {"status": resp.status_code, "body": resp.text[:400]})
        record("stopped", key)
        sys.exit(1)
    return dict(resp.json()) if resp.content else {}


def service_domains(om: httpx.Client, name: str) -> list[str]:
    body = must(
        f"get.{name}",
        om.get(f"/services/databaseServices/name/{name}", params={"fields": "domains"}),
    )
    return [str(d.get("fullyQualifiedName")) for d in body.get("domains") or []]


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
    before = {name: service_domains(om, name) for name in SERVICES}
    record("services.before", before)
    clash = [n for n in DOMAINS if om.get(f"/domains/name/{n}").status_code == 200]
    if clash or any(before.values()):
        record("stopped", {"existing_domains": clash, "service_domains": before})
        sys.exit(1)
    ids: dict[str, str] = {}
    for name, display in DOMAINS.items():
        body = must(
            f"create.{name}",
            om.post(
                "/domains",
                json={
                    "name": name,
                    "displayName": display,
                    "domainType": "Source-aligned",
                    "description": f"示例配置（org-draft §0，方案甲）：{display}领域。",
                },
            ),
        )
        ids[name] = str(body["id"])
        record(
            f"create.{name}",
            {"fqn": body.get("fullyQualifiedName"), "type": body.get("domainType")},
        )
    for svc, domain in SERVICES.items():
        current = must(
            f"get.{svc}",
            om.get(f"/services/databaseServices/name/{svc}", params={"fields": "domains"}),
        )
        ops = [{"op": "add", "path": "/domains", "value": [{"id": ids[domain], "type": "domain"}]}]
        must(
            f"patch.{svc}",
            om.patch(
                f"/services/databaseServices/{current['id']}",
                content=json.dumps(ops).encode(),
                headers={"Content-Type": "application/json-patch+json"},
            ),
        )
    after = {name: service_domains(om, name) for name in SERVICES}
    record("services.after", after)
    sample = {
        fqn: [
            d.get("fullyQualifiedName")
            for d in must(
                f"get.{fqn}", om.get(f"/tables/name/{fqn}", params={"fields": "domains"})
            ).get("domains")
            or []
        ]
        for fqn in (
            "mock-mes.default.mes.work_order",
            "mock-qms.qms.public.inspection_record",
            "mock-dw.default.mock_dw.dwd_inspection_value",
        )
    }
    record("tables.inherited_sample", sample)
    record("ok", after == {k: [v] for k, v in SERVICES.items()})


if __name__ == "__main__":
    main()
