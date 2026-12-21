"""048 内存委托。所有变更均经 ASGI 路由及公共审计，绝不注入生产工厂。"""

import json
import logging
from dataclasses import replace
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from my_data_samples import BASE, ME, OTHER, TABLE, TrustedRead, client

from contexture_bff.adapters.om_client import WriteOutcome
from contexture_bff.audit import AUDIT_LOGGER
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

PATH = f"{BASE}/tables/{TABLE}/follow"


class Delegated(TrustedRead):
    def __init__(self, initial: bool = False):
        super().__init__()
        from contexture_bff.adapters.om_my_data import FollowActions

        self.follow_actions = FollowActions(self.basic, self.send)
        self.sent: list[tuple[str, str, str | None]] = []
        self.mode = "completed"
        self.view: bool | None = True
        self.entity["followers"] = [{"id": OTHER}]
        self.row["_source"]["followers"] = [OTHER]
        if initial:
            self.toggle(True)
            self.row["_source"]["followers"].append(ME)

    def toggle(self, on: bool) -> None:
        self.entity["followers"] = [{"id": OTHER}] + ([{"id": ME}] if on else [])
        self.scope = replace(self.scope, followed_tables=frozenset({TABLE} if on else ()))

    async def basic(self, ctx: RequestContext, table: str) -> bool | None:
        assert ctx.user_id == "user-1-id" and table == TABLE
        return self.view

    async def send(
        self, ctx: RequestContext, method: str, path: str, body: str | None
    ) -> WriteOutcome:
        assert ctx.user_id == "user-1-id"
        self.sent.append((method, path, body))
        if self.mode == "denied":
            raise ContextureError("private.code", "secret-response", status_code=403)
        if self.mode == "timeout":
            raise TimeoutError("secret-response")
        if self.mode in ("pending_approval", "in_progress"):
            return WriteOutcome(status=self.mode, message="secret-response")
        if self.mode != "mismatch":
            self.toggle(method == "PUT")
        if self.mode == "lost":
            raise TimeoutError("secret-response")
        if self.mode == "revoked":
            self.view = False
        if self.mode == "switched":
            self.scope = replace(self.scope, user=OTHER)
        if self.mode == "malformed":
            return cast(WriteOutcome, {"status": "completed"})
        return WriteOutcome(status="completed", message="secret-response")


def mounted(gate: Delegated) -> TestClient:
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    return c


def audit(caplog: pytest.LogCaptureFixture, method: str, outcome: str) -> None:
    event = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER][-1]
    assert event["user_id"] == "user-1-id" and event["tenant_id"] == "local"
    assert event["agent_id"] and event["trace_id"] and event["occurred_at"]
    assert TABLE in event["resource"]["ref"] and event["policy_refs"]
    assert "ViewBasic" in event["policy_refs"][0]
    result = event["result_summary"]
    assert result["token_source"] == "session" and result["operation"] == "write"
    assert result["caller"] == ("followMyDataTable" if method == "PUT" else "unfollowMyDataTable")
    assert result["outcome"] == outcome and "secret-" not in caplog.text


@pytest.mark.parametrize("target", [True, False])
def test_delegated_change_and_idempotent_read(
    target: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = Delegated(not target)
    c = mounted(gate)
    method = "PUT" if target else "DELETE"
    for _ in range(2):
        r = c.request(method, PATH)
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
        assert r.json() == {
            "outcome": {"status": "completed"},
            "relation": {"following": target, "indexStatus": "lagging"},
        }
        audit(caplog, method, "completed")
        path = f"/tables/{TABLE}/followers"
        assert gate.sent == [(method, path if target else path + "/" + ME, ME if target else None)]
        assert gate.entity["followers"][0] == {"id": OTHER}
        assert "followers" not in gate.params[-1]["query_filter"]
    gate.row["_source"]["followers"] = [ME] if target else []
    assert c.get(PATH).json() == {"following": target, "indexStatus": "synced"}
    assert len(gate.sent) == 1


@pytest.mark.parametrize(
    "mode,status,outcome",
    [
        ("lost", 504, "unknown"),
        ("timeout", 504, "unknown"),
        ("malformed", 502, "unknown"),
        ("mismatch", 502, "unknown"),
        ("revoked", 403, "unknown"),
        ("switched", 403, "unknown"),
        ("denied", 403, "denied"),
        ("pending_approval", 200, "pending_approval"),
        ("in_progress", 200, "in_progress"),
    ],
)
@pytest.mark.parametrize("target", [True, False])
def test_unconfirmed_write_never_repeats(
    mode: str, status: int, outcome: str, target: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = Delegated(not target)
    gate.mode = mode
    c = mounted(gate)
    method = "PUT" if target else "DELETE"
    r = c.request(method, PATH)
    assert r.status_code == status and "secret-" not in r.text
    audit(caplog, method, outcome)
    if status == 200:
        assert r.json()["outcome"] == {"status": mode}
        assert r.json()["relation"]["following"] is not target
    else:
        assert "relation" not in r.json()
    if mode in {"lost", "timeout"}:
        assert c.get(PATH).json()["following"] is (target if mode == "lost" else not target)
    assert len(gate.sent) == 1


@pytest.mark.parametrize(
    "reason,status",
    [
        ("denied", 403),
        ("unknown", 503),
        ("deleted", 404),
        ("foreign", 404),
        ("missing", 503),
        ("cropped", 503),
        ("nonowner", 403),
    ],
)
def test_summary_and_change_recheck(
    reason: str, status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = Delegated(reason == "nonowner")
    c = mounted(gate)
    search = {"tab": "owned", "page": 1, "type": "table"}
    ref = c.post(BASE + "/search", json=search).json()["items"][0]["asset"]
    body = {"asset": ref, "search": search}
    assert c.post(BASE + "/summary", json=body).json()["canChangeFollow"] is True
    if reason in {"denied", "unknown"}:
        gate.view = False if reason == "denied" else None
        denied = c.post(BASE + "/summary", json=body)
        assert denied.status_code == status and "item" not in denied.json()
        event = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER][-1]
        assert event["result_summary"]["outcome"] == ("denied" if status == 403 else "failed")
        assert "row_count" not in event["result_summary"]
    elif reason == "deleted":
        gate.entity["deleted"] = True
    elif reason in {"foreign", "nonowner"}:
        gate.entity["owners"] = []
    elif reason == "missing":
        gate.scope = replace(gate.scope, followed_tables=None)
    else:
        gate.entity.pop("followers")
    method = "DELETE" if reason == "nonowner" else "PUT"
    r = c.request(method, PATH)
    audit(caplog, method, "denied" if status in (403, 404) else "failed")
    assert r.status_code == status and "relation" not in r.json()
    assert not gate.sent


@pytest.mark.parametrize("reason", ["omitted", "different", "stale", "unknown-view"])
def test_summary_does_not_infer_authority_from_stale_index(reason: str) -> None:
    gate = Delegated()
    original = gate.entity.copy()
    c = mounted(gate)
    search = {"tab": "owned", "page": 1, "type": "table"}
    ref = c.post(BASE + "/search", json=search).json()["items"][0]["asset"]
    if reason == "omitted":
        gate.entity.pop("followers")
    elif reason == "different":
        gate.entity["followers"] = [{"id": ME}]
    elif reason == "unknown-view":
        gate.view = None
    else:
        gate.entity["fullyQualifiedName"] = "renamed"
    result = c.post(BASE + "/summary", json={"asset": ref, "search": search})
    if reason == "stale":
        assert result.status_code == 409
    elif reason == "unknown-view":
        assert result.status_code == 503
    else:
        summary = result.json()
        assert summary["item"]["follow"] == "unknown" and "follow" in summary["unavailable"]
        assert summary["canChangeFollow"] is False
    assert original["id"] == TABLE and not gate.sent


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_no_identity_override_with_enabled_actions(method: str) -> None:
    gate = Delegated(method == "DELETE")
    c = mounted(gate)
    assert c.request(method, PATH, json={"userId": OTHER}).status_code == 422
    assert c.request(method, PATH, params={"user": OTHER}).status_code == 422
    assert c.request(method, PATH, headers={"X-My-Data-Recheck": "secret-proof"}).status_code == 422
    assert c.request(method, PATH, headers={"Origin": "https://other.invalid"}).status_code == 403
    assert not gate.sent and not gate.params


def test_new_replica_only_uses_current_relationship() -> None:
    gate = Delegated(True)
    assert mounted(gate).delete(PATH).status_code == 200
    replica = Delegated()
    replica.entity["owners"] = []
    replica.row["_source"]["followers"] = [ME]
    c = mounted(replica)
    for proof in ("forged", "stale", "foreign"):
        result = c.get(PATH, headers={"X-My-Data-Recheck": proof})
        assert result.status_code == 404 and "following" not in result.json()
    assert not replica.sent


@pytest.mark.parametrize("status", [401, 403, 404])
def test_revocation_drops_summary_and_audits_denial(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    class Revoked(Delegated):
        async def basic(self, ctx: RequestContext, table: str) -> bool:
            raise ContextureError("view.denied", "查看权限撤销", status_code=status)

    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = Revoked()
    c = mounted(gate)
    search = {"tab": "owned", "page": 1, "type": "table"}
    ref = c.post(BASE + "/search", json=search).json()["items"][0]["asset"]
    result = c.post(BASE + "/summary", json={"search": search, "asset": ref})
    assert result.status_code == status and "item" not in result.json()
    event = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER][-1]
    assert event["decision"] == "deny" and "row_count" not in event["result_summary"]


@pytest.mark.parametrize("mode", ["logout", "user", "unexpected", "cancel"])
async def test_no_further_read_after_session_loss(
    mode: str, caplog: pytest.LogCaptureFixture
) -> None:
    import asyncio

    import httpx
    from shell_helpers import SESSION_ID

    class Changed(Delegated):
        async def send(
            self, ctx: RequestContext, method: str, path: str, body: str | None
        ) -> WriteOutcome:
            outcome = await super().send(ctx, method, path, body)
            if mode == "cancel":
                raise asyncio.CancelledError()
            if mode in ("logout", "user"):
                old = sessions.sessions.pop(SESSION_ID)
                if mode == "user":
                    sessions.sessions[SESSION_ID] = replace(old, user_id="other")
            return outcome

        async def authorize(self, ctx: RequestContext):
            if self.sent and mode == "unexpected":
                raise RuntimeError("secret-after-write")
            return await super().authorize(ctx)

    gate = Changed()
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    c = mounted(gate)
    app = cast(FastAPI, c.app)
    sessions = app.state.services.sessions
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        cookies=dict(c.cookies.items()),
        headers={"Origin": "http://testserver"},
    ) as ac:
        if mode == "cancel":
            # Starlette BaseHTTPMiddleware 将下游取消报告为未收到响应。
            with pytest.raises(
                (asyncio.CancelledError, RuntimeError), match=r"^(No response returned\.)?$"
            ):
                await ac.put(PATH)
        else:
            r = await ac.put(PATH)
            assert r.status_code == {"logout": 401, "user": 403, "unexpected": 502}[mode]
            assert "relation" not in r.json()
    audit(caplog, "PUT", "unknown")
    assert len(gate.sent) == 1 and len(gate.params) == 1


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("mode", ["completed", "approval", "invalid", "timeout"])
def test_042_delegation_over_memory_only(
    method: str, mode: str, caplog: pytest.LogCaptureFixture
) -> None:
    import httpx

    from contexture_bff.adapters.om_client import OmClient

    calls: list[httpx.Request] = []

    class Exchange:
        async def exchange(self, subject_token: str, audience: str) -> str:
            assert subject_token and audience == "contexture-openmetadata"
            return "secret-delegated"

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if mode == "timeout":
            raise httpx.ReadTimeout("secret-timeout")
        if mode in ("approval", "invalid"):
            return httpx.Response(
                202,
                headers={
                    "X-OpenMetadata-Pending-Change": OTHER
                    if mode == "approval"
                    else "secret-invalid"
                },
                json={},
            )
        gate.toggle(method == "PUT")
        return httpx.Response(200, json={})

    class Transport(Delegated):
        async def send(
            self, ctx: RequestContext, method: str, path: str, body: str | None
        ) -> WriteOutcome:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
                om = OmClient(om_url="https://offline.invalid", exchanger=Exchange(), http=http)
                _, receipt = await om.request_write(ctx, method, path, json_body=body)
                return receipt

    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = Transport(method == "DELETE")
    result = mounted(gate).request(method, PATH)
    assert len(calls) == 1
    req = calls[0]
    assert req.headers["authorization"] == "Bearer secret-delegated"
    assert req.method == method and not req.url.query
    suffix = "/" + ME if method == "DELETE" else ""
    assert req.url.path == f"/api/v1/tables/{TABLE}/followers" + suffix
    assert req.content == (b"" if method == "DELETE" else json.dumps(ME).encode())
    assert "secret-" not in result.text
    if mode in ("timeout", "invalid"):
        assert result.status_code in (502, 504) and result.json()["code"] == "mydata.unknown"
        audit(caplog, method, "unknown")
    else:
        assert result.status_code == 200
        expected = (
            {"status": "completed"}
            if mode == "completed"
            else {"status": "pending_approval", "changeRequestId": OTHER}
        )
        assert result.json()["outcome"] == expected
        audit(caplog, method, expected["status"])
