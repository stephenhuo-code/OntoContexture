"""T037：集群内主体令牌接口（research R6，E4 修订）。

契约：contracts/openapi/bff.yaml issueAgentSubjectToken。

调用方以 runner 令牌认证，BFF 经 Omnigent GET /v1/me 核验得到会话所有者，只返回该用户的主体令牌。
接口只在集群内端口（internal_port）可达。
"""

import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeOidc, FakeSessions
from fastapi.testclient import TestClient

from contexture_bff.adapters.omnigent import OmnigentClient
from contexture_bff.adapters.sessions import SessionRecord
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings

PATH = "/bff/internal/v1/agent-subject-token"
RUNNER = "runner-token-abc"


class Exchanger:
    async def exchange(self, subject_token: str, audience: str) -> str:
        raise AssertionError("主体令牌接口不做令牌交换")


class Omni:
    def __init__(self) -> None:
        self.status = 200
        self.user = "user-1-id"
        self.seen: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/me"
        self.seen.append(request.headers.get("authorization", ""))
        if self.status != 200:
            return httpx.Response(self.status, json={"detail": "x"})
        return httpx.Response(200, json={"user_id": self.user, "is_admin": False})


def record(user: str = "user-1-id", access_in: int = 600, token: str = "access-1") -> SessionRecord:
    now = datetime.now(UTC)
    return SessionRecord(
        user_id=user,
        access_token=token,
        refresh_token="refresh-1",
        id_token="id-1",
        access_expires_at=now + timedelta(seconds=access_in),
        expires_at=now + timedelta(hours=8),
    )


@pytest.fixture
def omni() -> Omni:
    return Omni()


@pytest.fixture
def sessions() -> FakeSessions:
    return FakeSessions()


@pytest.fixture
def oidc() -> FakeOidc:
    return FakeOidc()


@pytest.fixture
def app(omni: Omni, sessions: FakeSessions, oidc: FakeOidc):  # type: ignore[no-untyped-def]
    http = httpx.AsyncClient(transport=httpx.MockTransport(omni.handler))
    services = Services(
        sessions=sessions,
        oidc=oidc,
        object_types=FakeObjectTypes(),
        object_data=FakeObjectData(),
        authenticator=None,
        omnigent=OmnigentClient(
            base_url="http://omnigent.example.svc",
            exchanger=Exchanger(),
            audience="a",
            agent_name="genius",
            http=http,
        ),
    )
    return create_app(
        BffSettings(
            tenant_id="local",
            public_url="http://testserver",
            internal_port=8081,
            om_user_sync=False,
        ),
        services=services,
    )


@pytest.fixture
def internal(app) -> TestClient:  # type: ignore[no-untyped-def]
    return TestClient(app, base_url="http://bff.example.svc:8081")


def auth(token: str = RUNNER) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _seed(sessions: FakeSessions, rec: SessionRecord) -> str:
    return await sessions.create_session(rec)


def test_returns_owner_subject_token(
    internal: TestClient, sessions: FakeSessions, omni: Omni
) -> None:
    import asyncio

    asyncio.run(_seed(sessions, record(user="someone-else", token="other")))
    asyncio.run(_seed(sessions, record()))
    r = internal.post(PATH, headers=auth())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["subject_token"] == "access-1"
    assert 0 < body["expires_in"] <= 600
    assert omni.seen == [f"Bearer {RUNNER}"]


def test_caller_cannot_choose_user(internal: TestClient, sessions: FakeSessions) -> None:
    import asyncio

    asyncio.run(_seed(sessions, record(user="victim", token="victim-token")))
    r = internal.post(PATH, headers=auth(), json={"user_sub": "victim"})
    assert r.status_code == 401
    assert r.json()["code"] == "auth.session_expired"


def test_refreshes_near_expiry(
    internal: TestClient, sessions: FakeSessions, oidc: FakeOidc
) -> None:
    import asyncio

    sid = asyncio.run(_seed(sessions, record(access_in=5)))
    r = internal.post(PATH, headers=auth())
    assert r.status_code == 200
    assert r.json()["subject_token"] == "access-refreshed"
    assert oidc.refreshed == ["refresh-1"]
    assert sessions.sessions[sid].access_token == "access-refreshed"


@pytest.mark.parametrize("status", [401, 403, 404])
def test_runner_token_rejected_by_omnigent(
    internal: TestClient, sessions: FakeSessions, omni: Omni, status: int
) -> None:
    import asyncio

    asyncio.run(_seed(sessions, record()))
    omni.status = status
    r = internal.post(PATH, headers=auth())
    assert (r.status_code, r.json()["code"]) == (401, "auth.session_expired")


def test_omnigent_down_is_502(internal: TestClient, omni: Omni) -> None:
    omni.status = 503
    r = internal.post(PATH, headers=auth())
    assert (r.status_code, r.json()["code"]) == (502, "agent.unavailable")


def test_no_session_after_logout(internal: TestClient) -> None:
    r = internal.post(PATH, headers=auth())
    assert (r.status_code, r.json()["code"]) == (401, "auth.session_expired")


def test_missing_bearer(internal: TestClient, omni: Omni) -> None:
    r = internal.post(PATH)
    assert (r.status_code, r.json()["code"]) == (401, "auth.session_expired")
    assert omni.seen == []


def test_browser_cookie_forbidden(internal: TestClient, omni: Omni) -> None:
    internal.cookies.set("ctx_session", "abc")
    r = internal.post(PATH, headers=auth())
    assert r.status_code == 403
    assert omni.seen == []


def test_not_on_public_port(app) -> None:  # type: ignore[no-untyped-def]
    public = TestClient(app, base_url="http://testserver")
    assert public.post(PATH, headers=auth()).status_code == 404


def test_public_routes_not_on_internal_port(internal: TestClient) -> None:
    assert internal.get("/bff/v1/me").status_code == 404


def test_audit_without_token(
    internal: TestClient, sessions: FakeSessions, caplog: pytest.LogCaptureFixture
) -> None:
    import asyncio

    asyncio.run(_seed(sessions, record()))
    caplog.set_level(logging.INFO, logger="contexture_bff.audit")
    assert internal.post(PATH, headers=auth()).status_code == 200
    events = [json.loads(r.message) for r in caplog.records if r.name == "contexture_bff.audit"]
    assert events and events[-1]["user_id"] == "user-1-id"
    assert events[-1]["resource"] == {"kind": "api", "ref": f"POST {PATH}"}
    assert events[-1]["action"] == "read"
    assert "access-1" not in caplog.text and RUNNER not in caplog.text
