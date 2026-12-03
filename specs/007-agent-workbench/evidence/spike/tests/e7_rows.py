"""E7 行数上限补测：结果确定大于 1001 行；对比无 LIMIT 与 Agent 自带 LIMIT 5000。"""
from e7_limits_common import *  # noqa: F403

X = "SELECT a.ordinal_position AS p FROM information_schema.columns a CROSS JOIN information_schema.columns b"
for tool in ["doris_ctx_sql", "doris_dw_sql", "mes_sql"]:
    err, n, dt, txt = call(tool, X)
    check(f"{tool} 无 LIMIT 的大结果最多返回 1001 行", not err and n == 1001, f"返回 {n} 行 {txt[:80] if err else ''}")
    err, n, dt, txt = call(tool, X + " LIMIT 5000")
    check(f"{tool} 自带 LIMIT 5000 时仍最多 1001 行", not err and n <= 1001, f"返回 {n} 行")
err, n, dt, txt = call("qms_sql", "SELECT g FROM generate_series(1, 5000) AS g")
check("qms_sql 大结果最多返回 1001 行", not err and n <= 1001, f"返回 {n} 行（PostgreSQL 无行数会话变量）")
summary()
