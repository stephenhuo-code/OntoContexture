"""bff 应用组装：配置、鉴权、追踪与错误处理一律来自公共库 contexture-core。"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from importlib import import_module
from types import ModuleType

from fastapi import FastAPI, Request, Response
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.routing import Match

from contexture_bff.adapters.data import McpObjectData, ObjectData
from contexture_bff.adapters.keycloak import KeycloakOidc, Oidc
from contexture_bff.adapters.om import ObjectTypes, OmObjectTypes
from contexture_bff.adapters.om_assets import AssetReader
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_my_data import OmReads
from contexture_bff.adapters.om_personas import collisions, directory
from contexture_bff.adapters.om_search import SearchService
from contexture_bff.adapters.om_shell import ShellService
from contexture_bff.adapters.om_sources import SourcesService
from contexture_bff.adapters.om_users import OmUserSync
from contexture_bff.adapters.sessions import PostgresSessionStore, SessionStore
from contexture_bff.api import (
    assets,
    auth,
    catalog,
    custom_properties,
    deps,
    me,
    my_data,
    objects,
    personas,
    shell,
    sources,
)
from contexture_bff.api import members as member_api
from contexture_bff.api import settings as personal_settings
from contexture_bff.app.custom_properties import CustomProperties
from contexture_bff.app.my_data import TrustedReads
from contexture_bff.app.settings_access import MemberVisibility, SettingsAccessService
from contexture_bff.audit import audit_operation
from contexture_bff.settings import BffSettings
from contexture_core.auth import Authenticator, RequestContext, TokenVerifier
from contexture_core.config import load_settings
from contexture_core.errors import ContextureError, install_error_handlers
from contexture_core.mcp import McpClient, TokenExchanger
from contexture_core.ontology import OntologyClient
from contexture_core.telemetry import configure_logging, setup_telemetry

logger = logging.getLogger(__name__)


def _batch_module(name: str) -> ModuleType | None:
    """只接入同一构建中的固定模块。模块内部依赖错误不能冒充未安装。"""
    try:
        return import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        return None


@dataclass
class Services:
    sessions: SessionStore
    oidc: Oidc
    object_types: ObjectTypes | None
    object_data: ObjectData | None
    authenticator: Authenticator | None
    # 005：OM 用户同步（research R13）与源系统元数据采集（经用户委托令牌调用 OM）
    om_users: OmUserSync | None = None
    sources: SourcesService | None = None
    # 006：资产搜索与只读摘要（同样经用户委托令牌调用 OM）
    assets: SearchService | None = None
    asset_reader: AssetReader | None = None
    # 042：AI 视图外壳（会话初始化、Persona 与领域、侧栏定制、待办数）
    shell: ShellService | None = None
    member_visibility: MemberVisibility | None = None

    def __post_init__(self) -> None:
        if self.shell is None:
            return
        om = self.shell.om
        personas = _batch_module("contexture_bff.adapters.om_personas")
        if personas is not None:
            self.shell.navigation_directory = personas.list_navigation_personas
            self.shell.collisions = personas.collisions
        members = _batch_module("contexture_bff.app.member_access")
        if members is not None and self.member_visibility is None:

            async def permission(ctx: RequestContext, path: str) -> object:
                if path not in ("/permissions/user", "/permissions/team"):
                    raise ContextureError("authz.denied", "不支持的成员权限目标", status_code=403)
                return await om.request(ctx, "GET", path, persona=False)

            self.member_visibility = members.member_visibility(
                SettingsAccessService(om).require_personal, permission
            )

    members: member_api.MemberRuntime | None = None
    my_data: TrustedReads | None = None
    # 049 生产路径按请求构造，保留个人审计目标和管理门禁。
    custom_properties: CustomProperties | None = None

    def bind_settings_reads(self) -> None:
        if self.shell is None:
            return
        om = self.shell.om
        personal = SettingsAccessService(om).require_personal
        if self.members is None:
            # 仅接受受信截止点，不以单次请求超时替代聚合预算。
            self.members = member_api.bind_runtime(
                om,
                personal=personal,
                audit_operation=audit_operation,
                timeout=None,
                directory=directory,
                collisions=collisions,
                mixed_verified=False,
            )
        if self.my_data is None:

            async def current_user(ctx: RequestContext) -> str:
                user = await personal(ctx)
                return user["id"]

            self.my_data = OmReads(om, require_personal=current_user)


def build_authenticator(settings: BffSettings) -> Authenticator:
    verifier = TokenVerifier(
        jwks_url=settings.jwks_url, issuer=settings.issuer, audience=settings.token_audience
    )
    return Authenticator(
        tenant_id=settings.tenant_id, verifier=verifier, token_source=deps.session_or_bearer
    )


async def _cleanup_loop(store: SessionStore, interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            removed = await store.cleanup()
            if removed:
                logger.info("清理过期会话 %d 条", removed)
        except Exception:
            logger.exception("清理过期会话失败")


def create_app(settings: BffSettings | None = None, *, services: Services | None = None) -> FastAPI:
    cfg = settings or load_settings(BffSettings)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if services is not None:
            yield
            return
        engine = create_async_engine(cfg.database_url, pool_pre_ping=True)
        store = PostgresSessionStore(engine)
        exchanger = TokenExchanger(
            token_url=cfg.token_url,
            client_id=cfg.client_id,
            client_secret=cfg.client_secret.get_secret_value(),
        )
        om_client = OmClient(om_url=cfg.om_url, exchanger=exchanger, audience=cfg.om_audience)
        app.state.services = Services(
            sessions=store,
            oidc=KeycloakOidc(cfg),
            object_types=OmObjectTypes(
                OntologyClient(
                    om_url=cfg.om_url,
                    token=cfg.om_token.get_secret_value(),
                    glossary=cfg.om_glossary,
                )
            ),
            object_data=McpObjectData(
                McpClient(
                    url=cfg.ai_gateway_mcp_url,
                    exchanger=exchanger,
                    audience=cfg.ai_gateway_audience,
                )
            ),
            authenticator=build_authenticator(cfg),
            om_users=OmUserSync(
                om_url=cfg.om_url,
                token_url=cfg.token_url,
                client_id=cfg.client_id,
                client_secret=cfg.client_secret.get_secret_value(),
            )
            if cfg.om_user_sync
            else None,
            sources=SourcesService(om_client),
            assets=SearchService(om_client),
            asset_reader=AssetReader(om_client),
            shell=ShellService(om_client),
        )
        app.state.services.bind_settings_reads()
        cleanup = asyncio.create_task(_cleanup_loop(store, cfg.session_cleanup_interval_seconds))
        try:
            yield
        finally:
            cleanup.cancel()
            await engine.dispose()

    app = FastAPI(title="织境 bff", version="0.1.0", lifespan=lifespan)
    app.state.settings = cfg
    if services is not None:
        if services.authenticator is None:
            services.authenticator = build_authenticator(cfg)
        # 令牌来源由 bff 统一决定：会话（浏览器）或 Bearer（直接调用）
        services.authenticator.token_source = deps.session_or_bearer
        app.state.services = services
    install_error_handlers(app)

    @app.middleware("http")
    async def allow_header(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """同一路径按方法拆成多个路由时，405 的 Allow 合并该路径全部方法（RFC 9110 §15.5.6）。"""
        response = await call_next(request)
        if request.url.path.startswith("/bff/v1/my-data/"):
            response.headers["Cache-Control"] = "private, no-store"
        if response.status_code == 405:
            methods = [
                m
                for m in ("GET", "POST", "PUT", "PATCH", "DELETE")
                if any(
                    route.matches({**request.scope, "method": m})[0] == Match.FULL
                    for route in app.router.routes
                )
            ]
            if methods:
                response.headers["Allow"] = ", ".join(methods)
        return response

    setup_telemetry(cfg, app)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(objects.router)
    app.include_router(sources.router)
    app.include_router(catalog.router)
    app.include_router(assets.router)
    app.include_router(my_data.router)
    app.include_router(shell.router)
    app.include_router(personal_settings.router)
    app.include_router(member_api.router)
    app.include_router(personas.router)
    app.include_router(custom_properties.router)
    return app


def run() -> None:
    """容器入口：结构化日志 + uvicorn。"""
    import uvicorn

    configure_logging()
    uvicorn.run(create_app(), host="0.0.0.0", port=8080, log_config=None)  # noqa: S104
