"""集成测试（需要 Docker）：真实 PostgreSQL 17 上迁移 0002 与会话外壳列读写（042 research R6）。"""

import asyncio
from collections.abc import Iterator
from dataclasses import replace

import pytest
from alembic import command
from alembic.config import Config
from shell_helpers import session_record
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from contexture_bff.adapters.sessions import PostgresSessionStore
from contexture_bff.migrate import MIGRATIONS, upgrade

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def database_url() -> Iterator[str]:
    container = (
        DockerContainer("postgres:17")
        .with_env("POSTGRES_USER", "bff")
        .with_env("POSTGRES_PASSWORD", "bff")
        .with_env("POSTGRES_DB", "bff")
        .with_exposed_ports(5432)
        .waiting_for(
            LogMessageWaitStrategy(
                "database system is ready to accept connections", times=2
            ).with_startup_timeout(60)
        )
    )
    with container:
        host = container.get_container_host_ip()
        port = container.get_exposed_port(5432)
        yield f"postgresql+asyncpg://bff:bff@{host}:{port}/bff"


async def test_old_session_readable_after_upgrade(database_url: str) -> None:
    # 迁移脚本内部用 asyncio.run，不能在测试的事件循环里直接调用，放到线程中运行
    await asyncio.to_thread(upgrade, database_url, "0001")
    engine = create_async_engine(database_url)
    store = PostgresSessionStore(engine)
    await asyncio.to_thread(upgrade, database_url)
    sid = await store.create_session(session_record())
    got = await store.get_session(sid)
    assert got is not None
    assert (got.persona_id, got.persona_state, got.domain_fqn) == (None, None, None)
    await engine.dispose()


async def test_shell_columns_round_trip(database_url: str) -> None:
    await asyncio.to_thread(upgrade, database_url)
    engine = create_async_engine(database_url)
    store = PostgresSessionStore(engine)
    sid = await store.create_session(session_record())
    await store.update_shell_state(
        sid, persona_id="p1", persona_state="deferred", domain_fqn="质量"
    )
    got = await store.get_session(sid)
    assert got is not None
    assert (got.persona_id, got.persona_state, got.domain_fqn) == ("p1", "deferred", "质量")
    # 令牌刷新（update_session）保留外壳列
    await store.update_session(sid, replace(got, access_token="new"))
    again = await store.get_session(sid)
    assert again is not None and again.access_token == "new" and again.domain_fqn == "质量"
    await engine.dispose()


def test_downgrade_and_upgrade_again(database_url: str) -> None:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(cfg, "head")  # 不依赖其他用例先升级
    command.downgrade(cfg, "0001")
    command.upgrade(cfg, "head")


async def test_token_refresh_does_not_overwrite_newer_shell_state(database_url: str) -> None:
    """PR #7 评审：刷新令牌用请求开始时读到的记录写回，不得覆盖刷新期间保存的 Persona 选择。"""
    await asyncio.to_thread(upgrade, database_url)
    engine = create_async_engine(database_url)
    store = PostgresSessionStore(engine)
    sid = await store.create_session(session_record())
    stale = await store.get_session(sid)
    assert stale is not None
    await store.update_shell_state(
        sid, persona_id="p2", persona_state="deferred", domain_fqn="质量"
    )
    await store.update_session(sid, replace(stale, access_token="refreshed"))
    got = await store.get_session(sid)
    assert got is not None and got.access_token == "refreshed"
    assert (got.persona_id, got.persona_state, got.domain_fqn) == ("p2", "deferred", "质量")
    await engine.dispose()
