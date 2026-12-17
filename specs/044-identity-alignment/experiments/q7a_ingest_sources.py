"""044 Q7a：按 005 流程以 engineer1 经 BFF 接入 mock-mes、mock-qms、mock-dw。

依据 research.md R7，方案乙。

负责人 2026-12-16 批准（经主协调会话转达）：工具箱内只读 Secret mock-sources/mock-readonly 的
mes-meta-ro、qms-meta-ro 键与 mock-sources/mock-dw-reader 的 password 键。密码只在本进程内存中使用：
不打印、不写日志、不落盘，请求体不记录。
流程（与 005 quickstart 场景 B 相同）：测试连接（任一必需项失败即停）→ 保存（每天 02:00）
→ 立即运行并等到成功 → 读取表数与字段数。出现任何失败即停，不回滚、不删除。
不动 ctx031-mes、devtest-*，不设领域，不建视图血缘任务。

    PYTHONPATH=tests:. uv run python specs/044-identity-alignment/experiments/q7a_ingest_sources.py
"""

import base64
import json
import subprocess
import sys
import time
from typing import Any

import httpx
from support.cluster import browser_session

GOLD = {"mock-mes": (13, 79), "mock-qms": (7, 53), "mock-dw": (8, 66)}


def record(key: str, value: Any) -> None:
    print(f"[{key}] {json.dumps(value, ensure_ascii=False)}", flush=True)


def secret_value(name: str, key: str) -> str:
    out = subprocess.run(  # noqa: S603 -- 参数固定，只读批准的 Secret 键
        [  # noqa: S607 -- 工具箱镜像中的 kubectl
            "kubectl",
            "-n",
            "mock-sources",
            "get",
            "secret",
            name,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return base64.b64decode(out).decode()


def sources() -> list[dict[str, Any]]:
    def item(
        name: str,
        display: str,
        stype: str,
        host: str,
        user: str,
        password: str,
        db: str,
        schema: str | None = None,
    ) -> dict[str, Any]:
        scope: dict[str, Any] = {"includeViews": True}
        if schema:
            scope["schemaFilterPattern"] = {"includes": [schema], "excludes": []}
        return {
            "name": name,
            "displayName": display,
            "serviceType": stype,
            "connection": {
                "hostPort": host,
                "username": user,
                "password": password,
                "database": db,
                "tls": False,
            },
            "scope": scope,
            "metadataSchedule": {"cron": "0 2 * * *"},
            "createLineageTask": False,
        }

    return [
        item(
            "mock-mes",
            "MES 生产执行系统",
            "Mysql",
            "mock-mes.mock-sources.svc:3306",
            "mes_meta_ro",
            secret_value("mock-readonly", "mes-meta-ro"),
            "mes",
        ),
        item(
            "mock-qms",
            "QMS 质量管理系统",
            "Postgres",
            "mock-qms-rw.mock-sources.svc:5432",
            "qms_meta_ro",
            secret_value("mock-readonly", "qms-meta-ro"),
            "qms",
            "^public$",
        ),
        item(
            "mock-dw",
            "数据仓库",
            "Doris",
            "doris-fe-service.contexture.svc:9030",
            "mock_dw_reader",
            secret_value("mock-dw-reader", "password"),
            "mock_dw",
        ),
    ]


def stop(key: str, resp: httpx.Response) -> None:
    """失败即停：只记录状态码与 BFF 的错误响应（005 已脱敏，不含请求体）。"""
    record(key, {"status": resp.status_code, "body": resp.text[:500]})
    record("stopped", key)
    sys.exit(1)


def test_connection(app: httpx.Client, src: dict[str, Any]) -> list[dict[str, Any]]:
    resp = app.post(
        "/bff/v1/sources/test-connection",
        json={"serviceType": src["serviceType"], "connection": src["connection"]},
    )
    if resp.status_code != 202:
        stop(f"{src['name']}.test_connection.submit", resp)
    workflow = resp.json()["workflowId"]
    for _ in range(90):
        time.sleep(2)
        poll = app.get(f"/bff/v1/sources/test-connection/{workflow}")
        if poll.status_code != 200:
            stop(f"{src['name']}.test_connection.poll", poll)
        body = poll.json()
        if body["status"] in ("Successful", "Failed"):
            steps = [
                {"name": s["name"], "mandatory": s["mandatory"], "passed": s["passed"]}
                for s in body["steps"]
            ]
            record(f"{src['name']}.test_connection", {"status": body["status"], "steps": steps})
            if any(s["mandatory"] and s["passed"] is not True for s in steps):
                record("stopped", f"{src['name']}.test_connection 必需项未通过")
                sys.exit(1)
            return steps
    record("stopped", f"{src['name']}.test_connection 超时")
    sys.exit(1)


def run_until_done(app: httpx.Client, name: str) -> dict[str, Any]:
    resp = app.post(f"/bff/v1/sources/{name}/pipelines/metadata/trigger")
    if resp.status_code != 202:
        stop(f"{name}.trigger", resp)
    for _ in range(120):
        time.sleep(5)
        runs = app.get(f"/bff/v1/sources/{name}/pipelines/metadata/runs")
        if runs.status_code != 200:
            stop(f"{name}.runs", runs)
        data = runs.json()["data"]
        if data and data[0]["pipelineState"] in ("success", "partialSuccess", "failed", "stopped"):
            run = data[0]
            summary = {
                "pipelineState": run["pipelineState"],
                "seconds": round(((run.get("endDate") or 0) - (run.get("startDate") or 0)) / 1000),
                "steps": [
                    {k: st.get(k) for k in ("name", "records", "warnings", "errors", "filtered")}
                    for st in run.get("steps") or []
                ],
            }
            record(f"{name}.run", summary)
            if run["pipelineState"] != "success":
                record("stopped", f"{name}.run 未成功")
                sys.exit(1)
            return summary
    record("stopped", f"{name}.run 超时")
    sys.exit(1)


def main() -> None:
    app = browser_session(
        "engineer1", "engineer1"
    )  # 两页登录由 support.cluster.keycloak_login 处理
    me = app.get("/bff/v1/me")
    record("session", {"status": me.status_code})
    existing = app.get("/bff/v1/sources")
    if existing.status_code != 200:
        stop("list_sources", existing)
    names = sorted(s["name"] for s in existing.json()["data"])
    record("sources.before", names)
    if set(GOLD) & set(names):
        record("stopped", f"已存在同名数据源 {sorted(set(GOLD) & set(names))}，不重复创建")
        sys.exit(1)
    results: dict[str, Any] = {}
    for src in sources():
        name = src["name"]
        test_connection(app, src)
        resp = app.post("/bff/v1/sources", json=src)
        if resp.status_code != 201:
            stop(f"{name}.create", resp)
        detail = resp.json()
        record(
            f"{name}.created",
            {
                "pipelines": [
                    {
                        k: p.get(k)
                        for k in ("kind", "name", "deployed", "schedule", "scheduleEnabled")
                    }
                    for p in detail.get("pipelines") or []
                ]
            },
        )
        run_until_done(app, name)
        got = app.get(f"/bff/v1/sources/{name}").json()
        counts = (got.get("tableCount"), got.get("columnCount"))
        results[name] = {"tables_columns": counts, "gold": GOLD[name], "ok": counts == GOLD[name]}
        record(f"{name}.counts", results[name])
    record("sources.after", sorted(s["name"] for s in app.get("/bff/v1/sources").json()["data"]))
    record("summary", results)


if __name__ == "__main__":
    main()
