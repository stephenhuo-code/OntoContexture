"""回收托管 runner（007）。

DOKS 实测 v0.24.0 的 kubernetes 提供方为每个会话常驻一个 runner、没有空闲超时。

外部无法得知 runner 对应会话的空闲时间（runner 不带会话标识，织境不开放 Omnigent 管理员视图），
所以按存活时长回收：删除已结束或创建超过 ``CTX_RUNNER_MAX_AGE_MINUTES`` 的
runner Job 及其令牌 Secret。
会话下一条消息时 Omnigent 会重新启动 runner（冷启动）。与沙箱命名空间的 ResourceQuota 一起限制资源。
以 CronJob 运行，只用自身 ServiceAccount 访问本命名空间的 Job。
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

SELECTOR = "app.kubernetes.io/managed-by=omnigent,omnigent.ai/role=sandbox-host"
SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")
log = logging.getLogger("contexture_omnigent.runner_reaper")


def _created(job: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(job["metadata"]["creationTimestamp"].replace("Z", "+00:00"))


def expired(
    jobs: list[dict[str, Any]], now: datetime, *, max_age: timedelta
) -> list[dict[str, Any]]:
    out = []
    for job in jobs:
        finished = not (job.get("status") or {}).get("active")
        if finished or now - _created(job) >= max_age:
            out.append(job)
    return out


def reap(http: httpx.Client, namespace: str, now: datetime, *, max_age: timedelta) -> list[str]:
    base = f"/apis/batch/v1/namespaces/{namespace}/jobs"
    listed = http.get(base, params={"labelSelector": SELECTOR})
    listed.raise_for_status()
    deleted: list[str] = []
    for job in expired(listed.json().get("items", []), now, max_age=max_age):
        name = job["metadata"]["name"]
        resp = http.delete(f"{base}/{name}", params={"propagationPolicy": "Background"})
        if resp.status_code not in (200, 202, 404):
            resp.raise_for_status()
        # runner 的一次性令牌 Secret（<job>-token）没有 ownerReference，不随 Job 删除（DOKS 实测）
        secret = http.delete(f"/api/v1/namespaces/{namespace}/secrets/{name}-token")
        if secret.status_code not in (200, 202, 404):
            secret.raise_for_status()
        deleted.append(name)
    return deleted


def main() -> int:  # pragma: no cover - 由 CronJob 运行，集群内验证
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    token = (SA / "token").read_text().strip()
    namespace = os.environ.get("CTX_SANDBOX_NAMESPACE") or (SA / "namespace").read_text().strip()
    host = os.environ["KUBERNETES_SERVICE_HOST"]
    port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
    http = httpx.Client(
        base_url=f"https://{host}:{port}",
        headers={"Authorization": f"Bearer {token}"},
        verify=str(SA / "ca.crt"),
        timeout=30,
    )
    max_age = timedelta(minutes=int(os.environ.get("CTX_RUNNER_MAX_AGE_MINUTES", "120")))
    try:
        deleted = reap(http, namespace, datetime.now(UTC), max_age=max_age)
    except httpx.HTTPError as exc:
        log.error(json.dumps({"event": "runner_reap_failed", "error": str(exc)[:300]}))
        return 1
    log.info(json.dumps({"event": "runner_reap_done", "deleted": deleted}))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
