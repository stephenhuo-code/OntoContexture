"""042 单元与契约测试辅助：以内存 OM（om_fake）构造外壳服务与带会话 Cookie 的测试应用。"""

from datetime import UTC, datetime, timedelta

from assets_helpers import om_client, reader, search_service
from bff_fakes import FakeObjectData, FakeObjectTypes, FakeOidc, FakeSessions, user_context
from fastapi.testclient import TestClient
from om_fake import FakeOM
from sources_helpers import service

from contexture_bff.adapters.om_shell import ShellService
from contexture_bff.adapters.sessions import SessionRecord
from contexture_bff.api.deps import current_context
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings

SESSION_ID = "shell-session-1"


def shell_service(om: FakeOM) -> ShellService:
    return ShellService(om_client(om))


def session_record(**shell: str | None) -> SessionRecord:
    now = datetime.now(UTC)
    return SessionRecord(
        user_id="user-1-id",
        access_token="access-token",
        refresh_token="refresh-1",
        id_token="id-1",
        access_expires_at=now + timedelta(minutes=5),
        expires_at=now + timedelta(hours=1),
        **shell,  # type: ignore[arg-type]
    )


def make_shell(
    om: FakeOM, roles: tuple[str, ...] = ("ai-engineer",), *, cookie: bool = True
) -> tuple[TestClient, FakeSessions]:
    """带会话 Cookie 的测试应用；current_context 被替换，会话行由 FakeSessions 提供。"""
    sessions = FakeSessions()
    sessions.sessions[SESSION_ID] = session_record()
    app = create_app(
        BffSettings(
            tenant_id="local", public_url="http://testserver", keycloak_organization="demo-factory"
        ),
        services=Services(
            sessions=sessions,
            oidc=FakeOidc(),
            object_types=FakeObjectTypes(),
            object_data=FakeObjectData(),
            authenticator=None,
            sources=service(om),
            assets=search_service(om),
            asset_reader=reader(om),
            shell=shell_service(om),
        ),
    )
    app.dependency_overrides[current_context] = lambda: user_context(roles=roles)
    client = TestClient(app)
    if cookie:
        client.cookies.set("ctx_session", SESSION_ID)
    return client, sessions
