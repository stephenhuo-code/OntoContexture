"""042 US4：个人空间未结任务数（FR-050、FR-051；research R4）。"""

from dataclasses import replace

from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell


def task_reads(om: FakeOM) -> list[dict[str, str]]:
    return [dict(r.url.params) for r in om.requests if r.url.path == "/api/v1/tasks/visible"]


def test_counts_open_tasks_with_one_row() -> None:
    om = FakeOM()
    om.open_tasks = 128
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/task-count")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"open": 128}
    [params] = task_reads(om)
    assert params["statusGroup"] == "open"
    assert params["limit"] == "1"
    assert "domain" not in params


def test_current_domain_is_applied() -> None:
    om = FakeOM()
    om.add_domain("质量")
    client, sessions = make_shell(om)
    sessions.sessions[SESSION_ID] = replace(sessions.sessions[SESSION_ID], domain_fqn="质量")
    assert client.get("/bff/v1/shell/task-count").status_code == 200
    [params] = task_reads(om)
    assert params["domain"] == "质量"


def test_om_failure_is_502() -> None:
    om = FakeOM()
    om.down = True
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/task-count")
    assert resp.status_code == 502
    assert resp.json()["code"] == "upstream.unavailable"


def test_missing_total_is_upstream_rejected_not_zero() -> None:
    """PR #7 评审：OM 响应缺少 paging.total 时如实报错，不伪造 0（宪法：不伪造结果）。"""
    om = FakeOM()
    om.open_tasks = 5
    om.tasks_without_total = True
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/task-count")
    assert resp.status_code == 502, resp.text
    assert resp.json()["code"] == "upstream.rejected"
