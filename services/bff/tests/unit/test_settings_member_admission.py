"""045/047 真实装配，替换 OM 出站传输。"""

import asyncio
import json
import logging
from typing import Any

import pytest
from bff_fakes import user_context
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.app.member_access import member_visibility
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_bff.audit import AUDIT_LOGGER
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

SELF = "/users/loggedInUser"
UID = "ac1ecffc-982b-42b4-bdb1-86de1cd887d8"
PERSONAL = f"/permissions/user/{UID}"
CHECKS = {"/permissions/user", "/permissions/team", "/permissions/type"}


class Reads:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.actor: RequestContext | None = None
        self.admin = False
        self.revoked = False
        self.admitted = False

    async def request(self, ctx: RequestContext, method: str, path: str, **kwargs: Any) -> Any:
        assert method == "GET" and kwargs["persona"] is False
        self.calls.append(path)
        if path == SELF:
            self.actor = ctx
            self.admitted = self.admin
            return {"id": UID, "name": "user1", "isAdmin": self.admin}
        assert ctx is self.actor
        if path == PERSONAL:
            self.admitted = not self.revoked
            if self.revoked:
                raise ContextureError("authz.denied", "denied", status_code=403)
        else:
            assert self.admitted and path in CHECKS
            if path == "/permissions/team":
                raise TimeoutError
        return {
            "resource": path.split("/")[2],
            "permissions": [{"operation": "ViewAll", "access": "allow"}],
        }


def test_admission_once_and_revocation(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    reads = Reads()
    monkeypatch.setattr(OmClient, "request", reads.request)
    client, _ = make_shell(FakeOM())
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        result = client.get("/bff/v1/settings/access").json()
    assert reads.calls[:2] == [SELF, PERSONAL]
    assert sorted(reads.calls[2:]) == sorted(CHECKS)
    assert result["memberUsers"] == result["members"] == result["properties"] == "visible"
    assert result["memberTeams"] == "unknown"
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert [(e["resource"]["ref"], e["result_summary"]["outcome"]) for e in events] == [
        ("user.self", "completed"),
        ("/bff/v1/settings/access", "partial"),
    ]
    reads.calls.clear()
    reads.admin = True
    assert client.get("/bff/v1/settings/access").json()["memberTeams"] == "visible"
    assert reads.calls == [SELF, "/permissions/type"]
    reads.calls.clear()
    reads.admin = False
    reads.revoked = True
    denied = client.get("/bff/v1/settings/access").json()
    assert denied["personal"] == denied["members"] == denied["properties"] == "denied"
    assert reads.calls == [SELF, PERSONAL]


async def test_admitted_checks_cancel_together() -> None:
    started = asyncio.Event()
    stopped: set[str] = set()
    active: set[str] = set()

    class Blocked(Reads):
        async def request(self, ctx: RequestContext, method: str, path: str, **kwargs: Any) -> Any:
            if path not in CHECKS:
                return await super().request(ctx, method, path, **kwargs)
            active.add(path)
            if active == CHECKS:
                started.set()
            try:
                await asyncio.Future[None]()
            finally:
                stopped.add(path)

    om = Blocked()

    async def get(ctx: RequestContext, path: str) -> object:
        return await om.request(ctx, "GET", path, persona=False)

    svc = SettingsAccessService(om, member_visibility=member_visibility(get))
    task = asyncio.create_task(svc.resolve_access(user_context()))
    try:
        await asyncio.wait_for(started.wait(), 2)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert stopped == CHECKS


async def test_type_timeout_keeps_independent_members() -> None:
    class SlowType(Reads):
        async def request(self, ctx: RequestContext, method: str, path: str, **kwargs: Any) -> Any:
            if path == "/permissions/type":
                raise TimeoutError
            return await super().request(ctx, method, path, **kwargs)

    async def lookup(ctx: RequestContext, om_admin: bool) -> tuple[bool, bool]:
        return False, True

    result = await SettingsAccessService(SlowType(), member_visibility=lookup).resolve_access(
        user_context()
    )
    assert result["properties"] == "unknown"
    assert result["memberUsers"] == "denied"
    assert result["memberTeams"] == result["members"] == "visible"


async def test_failed_member_callback_preserves_type_access() -> None:
    async def unavailable(ctx: RequestContext, om_admin: bool) -> tuple[None, None]:
        raise ContextureError("settings.access_unknown", "暂时无法核实权限", status_code=503)

    svc = SettingsAccessService(Reads(), member_visibility=unavailable)
    result = await svc.resolve_access(user_context())
    assert result["members"] == result["memberUsers"] == result["memberTeams"] == "unknown"
    assert result["properties"] == "visible"
