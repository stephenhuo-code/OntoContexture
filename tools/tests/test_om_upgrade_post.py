"""031 T012：升级后的重建步骤（FR-006，research R9）。"""

import json
from typing import Any

import httpx
import pytest

from tools import om_upgrade_post as post


class FakeOM:
    def __init__(self, app_results: dict[str, list[str]] | None = None) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        # 每次查询运行记录时依次返回的状态
        self.app_results = app_results or {
            "SearchIndexingApplication": ["running", "success"],
            "RdfIndexApp": ["running", "completed"],
        }
        # OM 的运行记录：触发前已有一次成功运行；触发后新记录异步出现（首次查询仍是旧记录）。
        # 2.1.1 实测：status 接口忽略 startTs，总是返回最近一次运行（031 T035）
        self.app_runs: dict[str, list[dict[str, Any]]] = {
            name: [{"timestamp": 100, "status": "success"}] for name in self.app_results
        }
        self.polls_since_trigger: dict[str, int] = {}
        self.trigger_rejections = 1
        self.run_states = ["running", "success"]
        self.deploy_ok = True

    def transport(self) -> httpx.MockTransport:
        def handler(req: httpx.Request) -> httpx.Response:
            body = json.loads(req.content) if req.content else None
            path = req.url.path
            self.calls.append((req.method, path, body))
            if path.startswith("/api/v1/apps/trigger/"):
                self.polls_since_trigger[path.split("/")[5]] = 0
                return httpx.Response(200, json={})
            if path.startswith("/api/v1/apps/name/") and path.endswith("/status"):
                name = path.split("/")[5]
                runs = self.app_runs[name]
                polls = self.polls_since_trigger.get(name)
                if polls is not None:
                    self.polls_since_trigger[name] = polls + 1
                    if polls >= 1:  # 新运行记录在触发后的第二次查询时出现
                        if len(runs) == 1:
                            runs.append({"timestamp": 200, "status": None})
                        queue = self.app_results[name]
                        runs[-1]["status"] = queue.pop(0) if len(queue) > 1 else queue[0]
                return httpx.Response(200, json={"data": [dict(runs[-1])]})
            if path == "/api/v1/services/ingestionPipelines" and req.method == "GET":
                data = [
                    {"id": "p1", "fullyQualifiedName": "mes.meta", "pipelineType": "metadata"},
                    {"id": "p2", "fullyQualifiedName": "mes.lineage", "pipelineType": "lineage"},
                ]
                return httpx.Response(200, json={"data": data, "paging": {}})
            if path == "/api/v1/services/ingestionPipelines/bulk/deploy":
                code = 200 if self.deploy_ok else 500
                return httpx.Response(200, json=[{"code": code, "reason": "x"} for _ in body or []])
            if path.startswith("/api/v1/services/ingestionPipelines/trigger/"):
                if self.trigger_rejections:
                    self.trigger_rejections -= 1
                    return httpx.Response(400, json={"message": "DAG not registered"})
                return httpx.Response(200, json={"code": 200})
            if path.endswith("/pipelineStatus"):
                state = self.run_states.pop(0) if len(self.run_states) > 1 else self.run_states[0]
                return httpx.Response(200, json={"data": [{"runId": "r1", "pipelineState": state}]})
            raise AssertionError(f"unexpected {req.method} {path}")

        return httpx.MockTransport(handler)


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


def run(om: FakeOM, **kw: Any) -> list[post.Step]:
    clock = Clock()
    with httpx.Client(base_url="http://om", transport=om.transport()) as http:
        return post.run_all(
            http,
            trigger_fqn=kw.get("trigger_fqn"),
            sleep=clock.sleep,
            clock=clock.now,
            timeout=kw.get("timeout", 600),
        )


def test_runs_steps_in_order_and_records_duration() -> None:
    om = FakeOM()
    steps = run(om)
    assert [s.name for s in steps] == [
        "search-reindex",
        "rdf-reindex",
        "deploy-pipelines",
        "trigger-pipeline",
    ]
    assert all(s.ok for s in steps)
    assert all(s.seconds >= 0 for s in steps)
    triggers = [c for c in om.calls if c[1].startswith("/api/v1/apps/trigger/")]
    assert triggers[0] == (
        "POST",
        "/api/v1/apps/trigger/SearchIndexingApplication",
        {"entities": ["all"], "recreateIndex": True},
    )
    assert triggers[1] == ("POST", "/api/v1/apps/trigger/RdfIndexApp", {"recreateIndex": True})


def test_bulk_deploys_every_pipeline_by_id() -> None:
    om = FakeOM()
    run(om)
    deploy = next(c for c in om.calls if c[1].endswith("/bulk/deploy"))
    assert deploy[2] == ["p1", "p2"]


def test_triggers_first_metadata_pipeline_retrying_until_dag_registered() -> None:
    om = FakeOM()
    steps = run(om)
    triggers = [c for c in om.calls if "/ingestionPipelines/trigger/" in c[1]]
    assert len(triggers) == 2 and triggers[-1][1].endswith("/p1")
    assert "mes.meta" in steps[-1].detail


def test_named_pipeline_can_be_chosen() -> None:
    om = FakeOM()
    run(om, trigger_fqn="mes.lineage")
    assert [c for c in om.calls if "/ingestionPipelines/trigger/" in c[1]][-1][1].endswith("/p2")


def test_waits_for_its_own_run_not_the_previous_success() -> None:
    """031 T035 实测：OM 忽略 startTs，触发后立即查询拿到的是上一次（成功）的运行；
    须等到本次触发的新运行。"""
    om = FakeOM({"SearchIndexingApplication": ["running", "failed"], "RdfIndexApp": ["completed"]})
    steps = run(om)
    assert [(s.name, s.ok) for s in steps] == [("search-reindex", False)]
    assert "failed" in steps[0].detail


def test_failed_app_run_stops_with_failure() -> None:
    om = FakeOM(app_results={"SearchIndexingApplication": ["failed"], "RdfIndexApp": ["success"]})
    steps = run(om)
    assert [s.name for s in steps] == ["search-reindex"]
    assert not steps[0].ok and "failed" in steps[0].detail


def test_app_run_that_never_finishes_times_out() -> None:
    om = FakeOM(app_results={"SearchIndexingApplication": ["running"], "RdfIndexApp": ["success"]})
    steps = run(om, timeout=30)
    assert not steps[0].ok and "超时" in steps[0].detail


def test_deploy_failure_stops_before_trigger() -> None:
    om = FakeOM()
    om.deploy_ok = False
    steps = run(om)
    assert steps[-1].name == "deploy-pipelines" and not steps[-1].ok


@pytest.mark.parametrize(
    "state,ok", [("success", True), ("partialSuccess", True), ("failed", False)]
)
def test_pipeline_run_outcome(state: str, ok: bool) -> None:
    om = FakeOM()
    om.run_states = [state]
    assert run(om)[-1].ok is ok


def test_main_exit_code_reflects_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing(*_: object, **__: object) -> list[post.Step]:
        return [post.Step("search-reindex", False, 1.0, "failed")]

    def passing(*_: object, **__: object) -> list[post.Step]:
        return [post.Step("x", True, 1.0, "")]

    monkeypatch.setattr(post, "run_all", failing)
    monkeypatch.setenv("OM_TOKEN", "tok")
    assert post.main(["--om-url", "http://om"]) == 1
    monkeypatch.setattr(post, "run_all", passing)
    assert post.main(["--om-url", "http://om"]) == 0
