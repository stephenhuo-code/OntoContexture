"""测试专用（044 T028）：在 Keycloak 中确保示例组织存在，并把测试账号加入该组织。

044 起 BFF 只接受令牌中含本部署组织（organization:<别名>）的登录；测试账号若不是组织成员，
端到端与集群测试都会被拒绝登录。本脚本只为测试环境补上这层成员关系。
组织、组与 OM 团队的正式初始化属于另立的初始化特性，该特性交付后由其取代本脚本。

- 以 contexture-provisioner 客户端凭证取令牌（环境变量同 tools.om_config.provisioner_token），
  凭证不打印、不写盘。
- realm 未开启 Organizations 时先开启（新建的 kind / lite 环境；共享环境已开启，不写）。
- 组织按 alias 在本地精确匹配（Keycloak 的 search 参数是否匹配别名未核实，research R13）；
  一页 100 条已满时报错停止，不猜测。
- 成员取自 deploy/components/keycloak/config/test-users.yaml，不含专门用于“非成员”测试的账号。
- 幂等，只增不删；测试账号在 realm 中不存在时报错停止。

用法：python -m tools.keycloak_test_org [别名]（默认由 tools.seed 调用）
"""

import os
import sys
from pathlib import Path
from typing import Any, cast

import httpx
import yaml

from tools.om_config import provisioner_token

TEST_USERS = (
    Path(__file__).resolve().parents[1] / "deploy/components/keycloak/config/test-users.yaml"
)
ORG_NAME = "示例零部件厂"  # org-draft §0
DEFAULT_ALIAS = "demo-factory"
PAGE = 100
# 专门验证“非组织成员被拒绝”的测试账号，不加入组织（044 T034）
OUTSIDERS = ("outsider1",)


def member_usernames(path: Path = TEST_USERS) -> list[str]:
    users = cast("list[dict[str, Any]]", yaml.safe_load(path.read_text(encoding="utf-8"))["users"])
    return [str(u["username"]) for u in users if u["username"] not in OUTSIDERS]


def _list(http: httpx.Client, url: str, what: str) -> list[dict[str, Any]]:
    resp = http.get(url, params={"first": 0, "max": PAGE})
    resp.raise_for_status()
    items = cast("list[dict[str, Any]]", resp.json())
    if len(items) >= PAGE:
        raise SystemExit(f"{what}返回满 {PAGE} 条，无法确定是否完整，已停止")
    return items


def _user_id(http: httpx.Client, username: str) -> str:
    resp = http.get("/users", params={"username": username, "exact": "true"})
    resp.raise_for_status()
    found = [u for u in resp.json() if u.get("username") == username]
    if not found:
        raise SystemExit(f"realm 中没有测试账号 {username}（test-users 未导入？），已停止")
    return str(found[0]["id"])


def _ensure_organizations_enabled(http: httpx.Client) -> None:
    """新建的 kind / lite 环境 realm 默认未开启 Organizations（共享环境已开启，此时不写）。

    请求体只含 realm 与 organizationsEnabled，同 research R8 的手工开启方式。"""
    url = http.base_url.copy_with(path=http.base_url.path.rstrip("/"))
    resp = http.get(url)
    resp.raise_for_status()
    realm = cast("dict[str, Any]", resp.json())
    if realm.get("organizationsEnabled") is True:
        return
    http.put(url, json={"realm": realm["realm"], "organizationsEnabled": True}).raise_for_status()
    print(f"Keycloak：realm {realm['realm']} 已开启 Organizations（测试专用）")


def ensure_test_org(http: httpx.Client, alias: str, usernames: list[str]) -> dict[str, int]:
    """http 的 base_url 为 <KEYCLOAK_URL>/admin/realms/<realm>。"""
    _ensure_organizations_enabled(http)
    orgs = _list(http, "/organizations", "组织列表")
    user_ids = [_user_id(http, name) for name in usernames]  # 先确认账号都在，再写入
    created = 0
    org = next((o for o in orgs if o.get("alias") == alias), None)
    if org is None:
        resp = http.post("/organizations", json={"name": ORG_NAME, "alias": alias, "enabled": True})
        resp.raise_for_status()
        org_id = resp.headers["location"].rstrip("/").rsplit("/", 1)[1]
        created = 1
    else:
        org_id = str(org["id"])
    members_url = f"/organizations/{org_id}/members"
    existing = {str(m["id"]) for m in _list(http, members_url, "组织成员列表")}
    added = 0
    for uid in user_ids:
        if uid in existing:
            continue
        http.post(members_url, json=uid).raise_for_status()
        added += 1
    return {
        "organization_created": created,
        "members_added": added,
        "members_existing": len(user_ids) - added,
    }


def run(alias: str) -> dict[str, int]:
    base = f"{os.environ['KEYCLOAK_URL']}/admin/realms/{os.environ['KEYCLOAK_REALM']}"
    headers = {"Authorization": f"Bearer {provisioner_token()}"}
    with httpx.Client(base_url=base, headers=headers, timeout=15) as http:
        return ensure_test_org(http, alias, member_usernames())


def main(argv: list[str]) -> int:
    alias = argv[0] if argv else os.environ.get("CTX_KEYCLOAK_ORGANIZATION", DEFAULT_ALIAS)
    result = run(alias)
    print(
        f"Keycloak 组织 {alias}（测试专用）：新建 {result['organization_created']}，"
        f"成员新增 {result['members_added']}、已存在 {result['members_existing']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
