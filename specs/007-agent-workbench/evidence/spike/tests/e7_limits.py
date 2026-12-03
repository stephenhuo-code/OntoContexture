"""E7 取数限制（T014）：直接调用实验 Toolbox 的 MCP（JSON-RPC over HTTP）。"""
import json, time
from common import *  # noqa: F403

TB = "http://spike-toolbox.agent-spike.svc.cluster.local:5000/mcp"
H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
httpx.post(TB, headers=H, json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e7", "version": "0"}}})

def call(tool, sql, timeout=90):
    t0 = time.time()
    r = httpx.post(TB, headers=H, timeout=timeout, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {"sql": sql}}})
    b = r.json(); res = b.get("result", {})
    content = res.get("content", [])
    err = res.get("isError") or "error" in b
    text = json.dumps(b.get("error") or (content[0]["text"] if content else ""), ensure_ascii=False)[:160]
    return err, len(content), round(time.time() - t0, 1), text

BIG = {"doris_ctx_sql": "SELECT * FROM information_schema.columns", "doris_dw_sql": "SELECT * FROM information_schema.columns",
       "mes_sql": "SELECT * FROM information_schema.columns", "qms_sql": "SELECT g FROM generate_series(1, 2000) AS g"}
SLOW = {"doris_ctx_sql": "SELECT sleep(40)", "doris_dw_sql": "SELECT sleep(40)", "mes_sql": "SELECT SLEEP(40)", "qms_sql": "SELECT pg_sleep(40)"}
TBL = {"doris_ctx_sql": "spike_e7_t", "doris_dw_sql": "spike_e7_t", "mes_sql": "spike_e7_t", "qms_sql": "spike_e7_t"}
for tool in ["doris_ctx_sql", "doris_dw_sql", "mes_sql", "qms_sql"]:
    err, n, dt, txt = call(tool, "SELECT 1 AS ok")
    check(f"{tool} 只读查询成功", not err and n == 1, txt)
    err, n, dt, txt = call(tool, BIG[tool])
    check(f"{tool} 超过 1000 行时最多返回 1001 行", not err and n <= 1001, f"返回 {n} 行")
    err, n, dt, txt = call(tool, SLOW[tool])
    check(f"{tool} 超过 30 秒被取消（不等满 40 秒）", dt < 38, f"{dt}s err={err} {txt[:100]}")
    for kind, sql in [("CREATE", f"CREATE TABLE {TBL[tool]} (id INT)"), ("INSERT", f"INSERT INTO {TBL[tool]} VALUES (1)"),
                      ("UPDATE", "UPDATE information_schema.tables SET table_name = 'x' WHERE 1 = 0"),
                      ("DELETE", f"DELETE FROM {TBL[tool]} WHERE 1 = 0"), ("DROP", f"DROP TABLE {TBL[tool]}")]:
        err, n, dt, txt = call(tool, sql)
        check(f"{tool} {kind} 失败", bool(err), txt[:120])
    err, n, dt, txt = call(tool, f"SELECT 1; CREATE TABLE {TBL[tool]}_m (id INT)")
    print(f"INFO {tool} 多语句：err={err} {txt[:140]}")
summary()
