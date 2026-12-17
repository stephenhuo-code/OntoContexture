"""042 shell_scope 依赖（research R7）：会话行的 Persona 与领域经真实路由作用到 OmClient。

用 005 的 GET /bff/v1/sources（列出 OM databaseServices）代表既有路由：
规则对 005/006 自动生效，适配器签名不变。
"""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeSessions, TokenOidc
from fastapi import FastAPI
from fastapi.testclient import TestClient
from om_fake import FakeOM
from sources_helpers import service
from support.jwt import ISSUER, JWKS_URL, LocalIssuer

from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings
from contexture_core.auth import Authenticator, TokenVerifier

P1, P2 = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
LIST = "/services/databaseServices"


def build() -> tuple[FastAPI, FakeOM]:
    om = FakeOM()
    issuer = LocalIssuer()
    svc = Services(
        sessions=FakeSessions(),
        oidc=TokenOidc(issuer),
        object_types=FakeObjectTypes(),
        object_data=FakeObjectData(),
        authenticator=Authenticator(
            tenant_id="local",
            verifier=TokenVerifier(
                jwks_url=JWKS_URL,
                issuer=ISSUER,
                audience="contexture-bff",
                http=httpx.Client(transport=issuer.transport()),
            ),
        ),
        sources=service(om),
    )
    return create_app(
        BffSettings(
            tenant_id="local", public_url="http://testserver", keycloak_organization="demo-factory"
        ),
        services=svc,
    ), om


def login(client: TestClient) -> str:
    resp = client.get("/bff/v1/auth/login")
    state = parse_qs(urlparse(resp.headers["location"]).query)["state"][0]
    assert (
        client.get("/bff/v1/auth/callback", params={"code": "c", "state": state}).status_code == 302
    )
    sid = client.cookies.get("ctx_session")
    assert sid
    return sid


def set_shell(app: FastAPI, sid: str, **cols: str | None) -> None:
    store = cast(FakeSessions, app.state.services.sessions)
    store.sessions[sid] = replace(store.sessions[sid], **cols)  # type: ignore[arg-type]


def list_requests(om: FakeOM) -> list[httpx.Request]:
    return [r for r in om.requests if r.url.path.endswith(LIST)]


def test_session_scope_reaches_existing_route() -> None:
    app, om = build()
    client = TestClient(app, follow_redirects=False)
    sid = login(client)
    set_shell(app, sid, persona_id=P1, persona_state="selected", domain_fqn="质量")
    assert client.get("/bff/v1/sources").status_code == 200
    req = list_requests(om)[-1]
    assert req.headers["X-OpenMetadata-Persona"] == P1
    assert req.url.params["domain"] == "质量"


def test_empty_shell_columns_request_unchanged() -> None:
    app, om = build()
    client = TestClient(app, follow_redirects=False)
    login(client)
    assert client.get("/bff/v1/sources").status_code == 200
    req = list_requests(om)[-1]
    assert "X-OpenMetadata-Persona" not in req.headers
    assert "domain" not in req.url.params


def test_bearer_call_has_no_scope() -> None:
    app, om = build()
    client = TestClient(app, follow_redirects=False)
    sid = login(client)
    set_shell(app, sid, persona_id=P1, domain_fqn="质量")
    oidc = cast(TokenOidc, app.state.services.oidc)
    token = oidc.issuer.token(realm_access={"roles": ["ai-engineer"]})
    client.cookies.clear()
    resp = client.get("/bff/v1/sources", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    req = list_requests(om)[-1]
    assert "X-OpenMetadata-Persona" not in req.headers
    assert "domain" not in req.url.params


def test_refreshed_session_keeps_scope() -> None:
    app, om = build()
    client = TestClient(app, follow_redirects=False)
    sid = login(client)
    set_shell(
        app,
        sid,
        persona_id=P2,
        domain_fqn="质量.来料检验",
    )
    store = cast(FakeSessions, app.state.services.sessions)
    store.sessions[sid] = replace(
        store.sessions[sid], access_expires_at=datetime.now(UTC) - timedelta(seconds=1)
    )
    old = store.sessions[sid].access_token
    assert client.get("/bff/v1/sources").status_code == 200
    assert store.sessions[sid].access_token != old
    assert store.sessions[sid].persona_id == P2
    req = list_requests(om)[-1]
    assert req.headers["X-OpenMetadata-Persona"] == P2
    assert req.url.params["domain"] == "质量.来料检验"


@pytest.mark.parametrize("rounds", [5])
async def test_concurrent_sessions_do_not_leak(rounds: int) -> None:
    app, om = build()
    sync = TestClient(app, follow_redirects=False)
    a = login(sync)
    sync.cookies.clear()
    b = login(sync)
    set_shell(app, a, persona_id=P1, domain_fqn="A")
    set_shell(app, b, persona_id=P2, domain_fqn="B")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:

        async def call(sid: str) -> int:
            resp = await http.get("/bff/v1/sources", cookies={"ctx_session": sid})
            return resp.status_code

        codes = await asyncio.gather(*[call(s) for _ in range(rounds) for s in (a, b)])
    assert set(codes) == {200}
    pairs = {
        (r.headers["X-OpenMetadata-Persona"], r.url.params["domain"]) for r in list_requests(om)
    }
    assert pairs == {(P1, "A"), (P2, "B")}
