"""E7 网关按角色授权（分层配置）：engineer1 / admin1 的委托令牌（azp = Agent，受众 = 网关）。"""
import json, re
from common import *  # noqa: F403

GW = "http://spike-gateway.agent-spike.svc.cluster.local:8080/mcp"
def session(user):
    tok = exchange(user_token(user), "contexture-ai-gateway").json()["access_token"]
    H = {**h(tok), "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    r = httpx.post(GW, headers=H, timeout=60, json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e7", "version": "0"}}})
    if r.headers.get("mcp-session-id"): H["mcp-session-id"] = r.headers["mcp-session-id"]
    httpx.post(GW, headers=H, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    return H
def rpc(H, method, params):
    r = httpx.post(GW, headers=H, timeout=90, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    m = re.search(r"\{.*\}", r.text, re.S)
    return r.status_code, (json.loads(m.group(0)) if m else {"raw": r.text[:200]})
res = {}
for user in ["engineer1", "admin1"]:
    H = session(user)
    s, b = rpc(H, "tools/list", {})
    names = sorted(t["name"] for t in b.get("result", {}).get("tools", []))
    res[user] = names
    print(f"INFO {user} tools/list {s}: {names}")
    for tool, args in [("toolbox_qms_sql_wrapped", {"sql": "SELECT 1 AS ok"}), ("toolbox_mes_sql_wrapped", {"sql": "SELECT 1 AS ok"}),
                       ("toolbox_doris_ctx_sql", {"sql": "SELECT 1 AS ok"}), ("om_search_metadata", {"query": "work_order", "size": 1}),
                       ("om_patch_entity", {"entityType": "table", "entityFqn": "x", "patch": "[]"}), ("om_create_entity", {})]:
        s, b = rpc(H, "tools/call", {"name": tool, "arguments": args})
        ok = "result" in b and not b["result"].get("isError")
        res[(user, tool)] = ok
        print(f"INFO {user} call {tool}: http={s} allowed={ok} {json.dumps(b, ensure_ascii=False)[:140]}")
check("engineer1 看不到 QMS 工具", not any("qms" in n for n in res["engineer1"]))
check("admin1 能看到 QMS 工具", any("qms" in n for n in res["admin1"]))
check("engineer1 调用 QMS 被拒", not res[("engineer1", "toolbox_qms_sql_wrapped")])
check("admin1 调用 QMS 成功", res[("admin1", "toolbox_qms_sql_wrapped")])
check("engineer1 / admin1 调用 MES 成功", res[("engineer1", "toolbox_mes_sql_wrapped")] and res[("admin1", "toolbox_mes_sql_wrapped")])
check("平台默认工具 doris_ctx_sql 两个角色都可用", res[("engineer1", "toolbox_doris_ctx_sql")] and res[("admin1", "toolbox_doris_ctx_sql")])
check("OM 只读工具 search_metadata 可用（令牌透传到 OM）", res[("engineer1", "om_search_metadata")] and res[("admin1", "om_search_metadata")])
check("OM 写工具对所有角色拒绝", not any(res[(u, t)] for u in ["engineer1", "admin1"] for t in ["om_patch_entity", "om_create_entity"]))
check("OM 写工具不出现在工具清单", not any(n in ("om_patch_entity", "om_create_entity", "om_create_lineage", "om_create_test_case") for u in ["engineer1", "admin1"] for n in res[u]))
summary()
