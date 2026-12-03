"""E7 备选方案：子查询包装 + LIMIT 1001。"""
from e7_limits_common import *  # noqa: F403

X = "SELECT a.ordinal_position AS p FROM information_schema.columns a CROSS JOIN information_schema.columns b"
for tool in ["mes_sql_wrapped", "doris_dw_sql_wrapped"]:
    for sql in [X, X + " LIMIT 5000", X + " ORDER BY p DESC LIMIT 5000"]:
        err, n, dt, txt = call(tool, sql)
        check(f"{tool} 最多 1001 行：{sql[-30:]}", not err and n == 1001, f"返回 {n} 行 {txt[:80] if err else ''}")
for sql in ["SELECT g FROM generate_series(1, 5000) AS g", "SELECT g FROM generate_series(1, 5000) AS g ORDER BY g DESC LIMIT 4000"]:
    err, n, dt, txt = call("qms_sql_wrapped", sql)
    check(f"qms_sql_wrapped 最多 1001 行：{sql[-30:]}", not err and n == 1001, f"返回 {n} 行 {txt[:80] if err else ''}")
for tool, sql in [("mes_sql_wrapped", "SELECT 1) AS x; DROP TABLE t; SELECT * FROM (SELECT 1"), ("qms_sql_wrapped", "SELECT 1) x; CREATE TABLE t(i int); SELECT * FROM (SELECT 1"),
                  ("mes_sql_wrapped", "SHOW TABLES"), ("mes_sql_wrapped", "DELETE FROM work_order")]:
    err, n, dt, txt = call(tool, sql)
    check(f"{tool} 拒绝非 SELECT / 注入：{sql[:30]}", bool(err), txt[:110])
err, n, dt, txt = call("mes_sql_wrapped", "SELECT table_name FROM information_schema.tables WHERE table_schema = 'mes'")
check("mes_sql_wrapped 可经 information_schema 查表结构（替代 SHOW）", not err and n > 0, f"{n} 行")
summary()
