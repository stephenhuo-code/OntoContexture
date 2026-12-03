"""bff 应用组装：配置、鉴权、追踪与错误处理一律来自公共库 contexture-core。"""

import asyncio
import contextlib
import logging
import socket
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.routing import Match

from contexture_bff.adapters.data import McpObjectData, ObjectData
from contexture_bff.adapters.keycloak import KeycloakOidc, Oidc
from contexture_bff.adapters.om import ObjectTypes, OmObjectTypes
from contexture_bff.adapters.om_assets import AssetReader
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_search import SearchService
from contexture_bff.adapters.om_sources import SourcesService
from contexture_bff.adapters.om_users import OmUserSync
from contexture_bff.adapters.omnigent import OmnigentClient
from contexture_bff.adapters.sessions import PostgresSessionStore, SessionStore
from contexture_bff.api import (
    agent_proxy,
    assets,
    assistant,
    auth,
    catalog,
    deps,
    internal_tokens,
    me,
    objects,
    sources,
)
from contexture_bff.settings import BffSettings
from contexture_core.auth import Authenticator, TokenVerifier
from contexture_core.config import load_settings
from contexture_core.errors import current_trace_id, install_error_handlers
from contexture_core.mcp import McpClient, TokenExchanger
from contexture_core.ontology import OntologyClient
from contexture_core.telemetry import configure_logging, setup_telemetry

logger = logging.getLogger(__name__)
INTERNAL_PREFIX = "/bff/internal/"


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
    # 007：Agent 工作台与页面助手（经用户委托令牌调用 Omnigent）
    omnigent: OmnigentClient | None = None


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
            omnigent=OmnigentClient(
                base_url=cfg.omnigent_url,
                exchanger=exchanger,
                audience=cfg.omnigent_audience,
                agent_name=cfg.omnigent_agent_name,
            )
            if cfg.omnigent_url
            else None,
        )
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

    @app.middleware("http")
    async def internal_port_partition(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """集群内端口只承载 /bff/internal/*，对外端口不承载（007 research R6）。"""
        server = request.scope.get("server")
        on_internal = bool(server) and server[1] == cfg.internal_port
        if on_internal != request.url.path.startswith(INTERNAL_PREFIX):
            return JSONResponse(
                {
                    "code": "request.not_found",
                    "message": "接口不存在",
                    "trace_id": current_trace_id(),
                },
                status_code=404,
            )
        return await call_next(request)

    setup_telemetry(cfg, app)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(objects.router)
    app.include_router(sources.router)
    app.include_router(catalog.router)
    app.include_router(assets.router)
    app.include_router(assistant.router)
    app.include_router(agent_proxy.router)
    app.include_router(internal_tokens.router)
    return app


def _listen(port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))  # noqa: S104
    sock.listen(2048)
    sock.set_inheritable(True)
    return sock


def run() -> None:
    """容器入口：结构化日志 + uvicorn；同一应用监听对外端口 8080 与集群内端口（internal_port）。"""
    import uvicorn

    configure_logging()
    app = create_app()
    cfg: BffSettings = app.state.settings
    server = uvicorn.Server(uvicorn.Config(app, log_config=None))
    server.run(sockets=[_listen(8080), _listen(cfg.internal_port)])
