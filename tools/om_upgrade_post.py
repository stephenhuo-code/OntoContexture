"""OM 升级（或回滚）后的重建步骤（031 FR-006，research R9）。

依次：全量重建搜索索引 → 重建 RDF → 重新部署全部采集任务 → 触发一个采集任务并等待结束。
每步记录耗时；任一步失败即停止，退出码 1。2.0.3 与 2.1.1 的接口相同，回滚后同样适用。

用法：python -m tools.om_upgrade_post --om-url http://openmetadata:8585 [--trigger <采集任务 FQN>]
令牌：OM_TOKEN，或导入服务账号（同 tools.om_config）；不打印。
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

APP_DONE_OK = {"success", "completed"}
APP_DONE_BAD = {"failed", "activeError", "stopped"}
RUN_DONE_OK = {"success", "partialSuccess"}
RUN_DONE_BAD = {"failed"}
POLL = 10.0


@dataclass
class Step:
    name: str
    ok: bool
    seconds: float
    detail: str


Sleep = Callable[[float], None]
Clock = Callable[[], float]


def _latest_run(http: httpx.Client, app: str) -> dict[str, Any]:
    # OM 的 status 接口忽略 startTs，总是返回最近一次运行（031 T035 实测）
    # 以运行的 timestamp 区分新旧
    resp = http.get(f"/api/v1/apps/name/{app}/status", params={"limit": 1})
    resp.raise_for_status()
    runs = resp.json().get("data") or []
    return runs[0] if runs else {}


def _run_app(
    http: httpx.Client, app: str, config: dict[str, Any], sleep: Sleep, clock: Clock, timeout: float
) -> tuple[bool, str]:
    previous = _latest_run(http, app).get("timestamp")
    http.post(f"/api/v1/apps/trigger/{app}", json=config).raise_for_status()
    deadline = clock() + timeout
    while True:
        run = _latest_run(http, app)
        status = run.get("status") if run.get("timestamp") != previous else None
        if status in APP_DONE_OK:
            return True, f"{app} {status}"
        if status in APP_DONE_BAD:
            return False, f"{app} {status}"
        if clock() >= deadline:
            return False, f"{app} 超时（{timeout:.0f} 秒，最后状态 {status}）"
        sleep(POLL)


def _pipelines(http: httpx.Client) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    params: dict[str, Any] = {"limit": 500}
    while True:
        resp = http.get("/api/v1/services/ingestionPipelines", params=params)
        resp.raise_for_status()
        body = resp.json()
        items += body.get("data") or []
        after = (body.get("paging") or {}).get("after")
        if not after:
            return items
        params["after"] = after


def _deploy(http: httpx.Client, pipes: list[dict[str, Any]]) -> tuple[bool, str]:
    ids = [p["id"] for p in pipes]
    if not ids:
        return True, "没有采集任务"
    resp = http.post("/api/v1/services/ingestionPipelines/bulk/deploy", json=ids)
    resp.raise_for_status()
    results = resp.json() or []
    bad = [r for r in results if int(r.get("code") or 0) != 200]
    if bad:
        return False, f"{len(bad)}/{len(ids)} 个部署失败：{bad[0].get('reason')}"
    return True, f"{len(ids)} 个已部署"


def _trigger(
    http: httpx.Client, pipe: dict[str, Any], sleep: Sleep, clock: Clock, timeout: float
) -> tuple[bool, str]:
    fqn = pipe["fullyQualifiedName"]
    start_ms = int(time.time() * 1000)
    deadline = clock() + timeout
    # 部署后 Airflow 需扫描登记 DAG，登记前 OM 返回 400（005 research R11）
    while True:
        resp = http.post(f"/api/v1/services/ingestionPipelines/trigger/{pipe['id']}")
        if resp.status_code < 400:
            break
        if resp.status_code != 400 or clock() >= deadline:
            return False, f"{fqn} 触发失败 HTTP {resp.status_code}"
        sleep(POLL)
    while True:
        resp = http.get(
            f"/api/v1/services/ingestionPipelines/{fqn}/pipelineStatus",
            params={"startTs": start_ms, "endTs": start_ms + 86_400_000},
        )
        resp.raise_for_status()
        runs = [r for r in resp.json().get("data") or [] if r.get("runId")]
        state = runs[0].get("pipelineState") if runs else None
        if state in RUN_DONE_OK:
            return True, f"{fqn} {state}"
        if state in RUN_DONE_BAD:
            return False, f"{fqn} {state}"
        if clock() >= deadline:
            return False, f"{fqn} 超时（最后状态 {state}）"
        sleep(POLL)


def run_all(
    http: httpx.Client,
    trigger_fqn: str | None = None,
    sleep: Sleep = time.sleep,
    clock: Clock = time.monotonic,
    timeout: float = 3600,
) -> list[Step]:
    steps: list[Step] = []

    def step(name: str, fn: Callable[[], tuple[bool, str]]) -> bool:
        t0 = clock()
        ok, detail = fn()
        steps.append(Step(name, ok, round(clock() - t0, 1), detail))
        print(json.dumps(steps[-1].__dict__, ensure_ascii=False), file=sys.stderr)
        return ok

    search = {"entities": ["all"], "recreateIndex": True}
    if not step(
        "search-reindex",
        lambda: _run_app(http, "SearchIndexingApplication", search, sleep, clock, timeout),
    ):
        return steps
    if not step(
        "rdf-reindex",
        lambda: _run_app(http, "RdfIndexApp", {"recreateIndex": True}, sleep, clock, timeout),
    ):
        return steps
    pipes = _pipelines(http)
    if not step("deploy-pipelines", lambda: _deploy(http, pipes)):
        return steps
    target = next(
        (p for p in pipes if p["fullyQualifiedName"] == trigger_fqn)
        if trigger_fqn
        else (p for p in pipes if p.get("pipelineType") == "metadata"),
        None,
    )
    if target is None:
        steps.append(
            Step("trigger-pipeline", False, 0.0, f"找不到采集任务 {trigger_fqn or '（metadata）'}")
        )
        return steps
    step("trigger-pipeline", lambda: _trigger(http, target, sleep, clock, timeout))
    return steps


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="OM 升级后的重建步骤（031）")
    parser.add_argument("--om-url", default=os.environ.get("CTX_OM_URL", "http://localhost:8585"))
    parser.add_argument("--trigger", help="要触发的采集任务 FQN；默认第一个 metadata 类任务")
    parser.add_argument("--timeout", type=float, default=3600, help="每步超时秒数")
    args = parser.parse_args(argv)
    token = os.environ.get("OM_TOKEN")
    if not token:
        from tools.om_config import provisioner_token

        token = provisioner_token()
    with httpx.Client(base_url=args.om_url, timeout=60) as http:
        http.headers["Authorization"] = f"Bearer {token}"
        steps = run_all(http, trigger_fqn=args.trigger, timeout=args.timeout)
    for s in steps:
        print(f"{'✔' if s.ok else '✘'} {s.name}：{s.detail}（{s.seconds} 秒）")
    return 0 if steps and all(s.ok for s in steps) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
