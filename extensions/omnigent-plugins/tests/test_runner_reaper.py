"""007：runner 回收（v0.24.0 kubernetes 提供方没有空闲超时，DOKS 实测 runner 累积耗尽集群）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from contexture_omnigent.runner_reaper import SELECTOR, expired, reap

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def job(name: str, minutes_ago: int, active: int = 1) -> dict[str, Any]:
    created = (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"metadata": {"name": name, "creationTimestamp": created}, "status": {"active": active}}


def test_selector_matches_omnigent_runner_labels() -> None:
    assert SELECTOR == "app.kubernetes.io/managed-by=omnigent,omnigent.ai/role=sandbox-host"


def test_expired_by_age() -> None:
    jobs = [job("old", 130), job("young", 30), job("edge", 120)]
    assert [j["metadata"]["name"] for j in expired(jobs, NOW, max_age=timedelta(minutes=120))] == [
        "old",
        "edge",
    ]


def test_finished_jobs_always_removed() -> None:
    assert [
        j["metadata"]["name"]
        for j in expired([job("done", 5, active=0)], NOW, max_age=timedelta(hours=2))
    ] == ["done"]


def test_reap_deletes_with_background_propagation() -> None:
    seen: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, dict(request.url.params) or None))
        if request.method == "GET":
            return httpx.Response(200, json={"items": [job("old", 300), job("young", 10)]})
        return httpx.Response(200, json={})

    http = httpx.Client(base_url="https://k8s", transport=httpx.MockTransport(handler))
    deleted = reap(http, "omnigent-sandboxes", NOW, max_age=timedelta(hours=2))
    assert deleted == ["old"]
    assert seen[0] == (
        "GET",
        "/apis/batch/v1/namespaces/omnigent-sandboxes/jobs",
        {"labelSelector": SELECTOR},
    )
    assert seen[1][:2] == ("DELETE", "/apis/batch/v1/namespaces/omnigent-sandboxes/jobs/old")
    assert seen[1][2] == {"propagationPolicy": "Background"}
    assert seen[2][:2] == ("DELETE", "/api/v1/namespaces/omnigent-sandboxes/secrets/old-token")
    assert len(seen) == 3


def test_reap_list_failure_raises() -> None:
    http = httpx.Client(
        base_url="https://k8s", transport=httpx.MockTransport(lambda r: httpx.Response(403))
    )
    with pytest.raises(httpx.HTTPStatusError):
        reap(http, "ns", NOW, max_age=timedelta(hours=2))
