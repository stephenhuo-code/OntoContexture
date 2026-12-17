"""044：登录回调与会话刷新时的组团队同步接线与审计（T016），组织校验（T024）。"""

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from urllib.parse import parse_qs, urlparse

import httpx
import httpx2
import pytest
from bff_fakes import FakeSessions, TokenOidc
from fastapi.testclient import TestClient
from support.jwt import ISSUER, JWKS_URL, LocalIssuer

from contexture_bff.adapters.om_users import OmUserSync
from contexture_bff.audit import AUDIT_LOGGER
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings
from contexture_core.auth import Authenticator, TokenVerifier

ALIAS = "demo-factory"


class RecordingSync:
    """代替 OmUserSync：记录调用，并按预设对部分组回调 on_skip。"""

    def __init__(self, skip: list[tuple[str | None, str]] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.skip = skip or []

    async def sync(
        self, username: str, roles: Any, groups: Any, *, alias: str, on_skip: Any
    ) -> None:
        self.calls.append(
            {
                "username": username,
                "roles": list(roles),
                "groups": None if groups is None else list(groups),
                "alias": alias,
            }
        )
        for path, reason in self.skip:
            on_skip(path, reason)


@pytest.fixture
def issuer() -> LocalIssuer:
    return LocalIssuer()


@pytest.fixture
def sessions() -> FakeSessions:
    return FakeSessions()


def make_client(
    issuer: LocalIssuer, oidc: TokenOidc, sessions: FakeSessions, sync: RecordingSync
) -> TestClient:
    settings = BffSettings(
        tenant_id="local", public_url="http://testserver", keycloak_organization=ALIAS
    )
    verifier = TokenVerifier(
        jwks_url=JWKS_URL,
        issuer=ISSUER,
        audience="contexture-bff",
        http=httpx.Client(transport=issuer.transport()),
    )
    services = Services(
        sessions=sessions,
        oidc=oidc,
        object_types=None,
        object_data=None,
        authenticator=Authenticator(tenant_id="local", verifier=verifier),
        om_users=cast(OmUserSync, sync),
    )
    return TestClient(
        create_app(settings, services=services),
        follow_redirects=False,
        raise_server_exceptions=False,
    )


def login(client: TestClient) -> httpx2.Response:
    resp = client.get("/bff/v1/auth/login")
    state = parse_qs(urlparse(resp.headers["location"]).query)["state"][0]
    return client.get("/bff/v1/auth/callback", params={"code": "c1", "state": state})


def audit_events(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]


# ---------- T016：同步接线 ----------


def test_callback_passes_groups_roles_and_alias(
    issuer: LocalIssuer, sessions: FakeSessions
) -> None:
    sync = RecordingSync()
    oidc = TokenOidc(issuer, claims={"groups": ["/工厂/质检/QC-A"]})
    resp = login(make_client(issuer, oidc, sessions, sync))
    assert resp.status_code == 302
    assert sync.calls == [
        {
            "username": "user1",
            "roles": ["ai-engineer", "offline_access"],
            "groups": ["/工厂/质检/QC-A"],
            "alias": ALIAS,
        }
    ]


def test_callback_passes_none_when_groups_claim_missing(
    issuer: LocalIssuer, sessions: FakeSessions
) -> None:
    sync = RecordingSync()
    login(make_client(issuer, TokenOidc(issuer), sessions, sync))
    assert sync.calls[0]["groups"] is None


def test_refresh_also_syncs_groups(issuer: LocalIssuer, sessions: FakeSessions) -> None:
    sync = RecordingSync()
    oidc = TokenOidc(issuer, claims={"groups": ["/工厂/乙班"]})
    client = make_client(issuer, oidc, sessions, sync)
    login(client)
    ((_, record),) = sessions.sessions.items()
    record.access_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    assert client.get("/bff/v1/me").status_code == 200
    assert len(sync.calls) == 2
    assert sync.calls[1]["groups"] == ["/工厂/乙班"]
    assert sync.calls[1]["alias"] == ALIAS


def test_skips_are_audited_and_logged_without_blocking_login(
    issuer: LocalIssuer, sessions: FakeSessions, caplog: pytest.LogCaptureFixture
) -> None:
    sync = RecordingSync(
        skip=[
            ("/工厂/缺团队", "team_missing"),
            ("/工厂/质检", "team_not_group"),
            ("/工厂/a::b", "invalid_group_name"),
            (None, "groups_claim_missing"),
        ]
    )
    with caplog.at_level(logging.INFO):
        resp = login(make_client(issuer, TokenOidc(issuer), sessions, sync))
    assert resp.status_code == 302 and resp.headers["location"] == "/home"
    events = audit_events(caplog)
    assert [(e["resource"], e["reason"]) for e in events] == [
        ({"kind": "team", "ref": "/工厂/缺团队"}, "team_missing"),
        ({"kind": "team", "ref": "/工厂/质检"}, "team_not_group"),
        ({"kind": "team", "ref": "/工厂/a::b"}, "invalid_group_name"),
        ({"kind": "api", "ref": "groups"}, "groups_claim_missing"),
    ]
    assert all(e["action"] == "login" and e["user_id"] == "user-1-id" for e in events)
    assert all(len(e["trace_id"]) == 32 for e in events)
    warnings = [
        r for r in caplog.records if r.levelno == logging.WARNING and r.name != AUDIT_LOGGER
    ]
    assert len(warnings) == 4


# ---------- T024：组织校验（FR-008~011） ----------


@pytest.mark.parametrize(
    "organization",
    [None, [], ["other-org"], {"other-org": {}}, "demo-factory"],
)
def test_callback_rejects_token_without_deployment_organization(
    issuer: LocalIssuer,
    sessions: FakeSessions,
    caplog: pytest.LogCaptureFixture,
    organization: Any,
) -> None:
    sync = RecordingSync()
    oidc = TokenOidc(issuer, claims={"organization": organization})
    with caplog.at_level(logging.INFO):
        resp = login(make_client(issuer, oidc, sessions, sync))
    assert resp.status_code == 303
    location = urlparse(resp.headers["location"])
    assert location.path == "/auth/error"
    query = parse_qs(location.query)
    assert query["reason"] == ["not_member"]
    assert query["return_to"] == ["/home"]
    assert len(query["trace_id"][0]) == 32
    assert sync.calls == []  # 不在 OM 建档
    assert sessions.sessions == {}  # 不创建会话
    (event,) = audit_events(caplog)
    assert event["action"] == "login"
    assert event["decision"] == "deny"
    assert event["reason"] == "not_member"
    assert event["resource"] == {"kind": "api", "ref": f"organization:{ALIAS}"}
    assert event["policy_refs"] == [f"organization:{ALIAS}"]


@pytest.mark.parametrize(
    "organization", [["demo-factory"], ["other-org", "demo-factory"], {"demo-factory": {"id": "x"}}]
)
def test_callback_accepts_both_claim_shapes(
    issuer: LocalIssuer, sessions: FakeSessions, organization: Any
) -> None:
    sync = RecordingSync()
    oidc = TokenOidc(issuer, claims={"organization": organization})
    resp = login(make_client(issuer, oidc, sessions, sync))
    assert resp.status_code == 302
    assert len(sync.calls) == 1


def test_refresh_without_organization_ends_session(
    issuer: LocalIssuer, sessions: FakeSessions, caplog: pytest.LogCaptureFixture
) -> None:
    sync = RecordingSync()
    oidc = TokenOidc(issuer)
    client = make_client(issuer, oidc, sessions, sync)
    login(client)
    ((_, record),) = sessions.sessions.items()
    record.access_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    oidc.claims["organization"] = None  # 管理员把用户移出组织后，刷新得到的令牌不再含组织
    with caplog.at_level(logging.INFO):
        resp = client.get("/bff/v1/me")
    assert resp.status_code == 401
    assert sessions.sessions == {}
    assert len(sync.calls) == 1  # 刷新时不再同步
    assert [e["reason"] for e in audit_events(caplog)] == ["not_member"]
