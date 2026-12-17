"""044 T039 第 0 步（负责人 2026-12-17 在 044 会话批准）：在共享 OM 建组织根团队 demo-factory。

BusinessUnit，挂在 Organization 下；显示名取自 org-draft §0。已存在则不改动，只报告。
这是共享环境手工改动（登记见 research R8 同节），将由初始化脚本特性脚本化。

    PYTHONPATH=tests:. uv run python \
      specs/044-identity-alignment/experiments/t039_create_om_org_root.py <OM 地址>
"""

import json
import sys

import httpx

from tools.om_config import provisioner_token

NAME = "demo-factory"
DISPLAY = "示例零部件厂"


def main(om_url: str) -> None:
    http = httpx.Client(
        base_url=f"{om_url}/api/v1",
        headers={"Authorization": f"Bearer {provisioner_token()}"},
        timeout=30,
    )
    existing = http.get(f"/teams/name/{NAME}", params={"fields": "parents"})
    if existing.status_code == 200:
        t = existing.json()
        print(
            "RESULT "
            + json.dumps(
                {
                    "created": False,
                    "teamType": t.get("teamType"),
                    "parents": [p["name"] for p in t.get("parents") or []],
                },
                ensure_ascii=False,
            )
        )
        return
    if existing.status_code != 404:
        raise SystemExit(f"查询团队失败：{existing.status_code}")
    org = http.get("/teams/name/Organization")
    org.raise_for_status()
    resp = http.post(
        "/teams",
        json={
            "name": NAME,
            "displayName": DISPLAY,
            "teamType": "BusinessUnit",
            "parents": [org.json()["id"]],
        },
    )
    if resp.status_code != 201:
        raise SystemExit(f"创建失败：{resp.status_code} {resp.text[:300]}")
    t = resp.json()
    print(
        "RESULT "
        + json.dumps(
            {
                "created": True,
                "id": t["id"],
                "teamType": t["teamType"],
                "parents": [p["name"] for p in t.get("parents") or []],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main(sys.argv[1])
