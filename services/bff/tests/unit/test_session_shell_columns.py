"""042 会话行外壳列（data-model 2，research R6）：迁移 0002 与会话记录。

迁移以 Alembic 离线模式生成 PostgreSQL SQL 校验（开发机无 Docker）；真实库读写见
integration/test_session_shell_store.py。
"""

import io
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, redirect_stdout
from dataclasses import replace
from typing import Any, cast

from alembic import command
from alembic.config import Config
from bff_fakes import FakeSessions
from shell_helpers import session_record
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine

from contexture_bff.adapters.sessions import PostgresSessionStore, SessionRecord, sessions_table
from contexture_bff.migrate import MIGRATIONS

COLUMNS = ("persona_id", "persona_state", "domain_fqn")


def offline_sql(revisions: str, *, down: bool = False) -> str:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.set_main_option("sqlalchemy.url", "postgresql+asyncpg://offline/bff")
    out = io.StringIO()
    cfg.stdout = out
    with redirect_stdout(out):
        if down:
            command.downgrade(cfg, revisions, sql=True)
        else:
            command.upgrade(cfg, revisions, sql=True)
    return out.getvalue()


def test_upgrade_adds_three_nullable_text_columns() -> None:
    sql = offline_sql("0001:0002")
    for col in COLUMNS:
        assert f"ALTER TABLE sessions ADD COLUMN {col} TEXT" in sql
    assert "NOT NULL" not in sql.split("ALTER TABLE sessions", 1)[1]


def test_downgrade_drops_the_columns() -> None:
    sql = offline_sql("0002:0001", down=True)
    for col in COLUMNS:
        assert f"ALTER TABLE sessions DROP COLUMN {col}" in sql


def test_table_metadata_has_nullable_columns() -> None:
    for col in COLUMNS:
        assert sessions_table.c[col].nullable


def test_record_defaults_are_empty() -> None:
    """旧会话（三列为空）照常可读。"""
    record = session_record()
    assert (record.persona_id, record.persona_state, record.domain_fqn) == (None, None, None)
    assert {"persona_id", "persona_state", "domain_fqn"} <= set(SessionRecord.__dataclass_fields__)


async def test_fake_store_updates_only_shell_columns() -> None:
    store = FakeSessions()
    sid = await store.create_session(session_record())
    await store.update_shell_state(
        sid, persona_id="p1", persona_state="selected", domain_fqn="质量"
    )
    got = await store.get_session(sid)
    assert got is not None
    assert (got.persona_id, got.persona_state, got.domain_fqn) == ("p1", "selected", "质量")
    assert got.access_token == "access-token"


class _CaptureConn:
    def __init__(self, sink: list[Any]) -> None:
        self.sink = sink

    async def execute(self, statement: Any) -> None:
        self.sink.append(statement)


class _CaptureEngine:
    """只记录 update_session 发出的语句，不连接数据库。"""

    def __init__(self) -> None:
        self.statements: list[Any] = []

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[_CaptureConn]:
        yield _CaptureConn(self.statements)


async def test_token_update_does_not_write_shell_columns() -> None:
    """PR #7 评审：刷新令牌时 update_session 只写令牌相关列，不把请求开始时读到的外壳列旧值写回。"""
    engine = _CaptureEngine()
    store = PostgresSessionStore(cast(AsyncEngine, engine))
    stale = replace(session_record(), persona_id="old", persona_state="selected", domain_fqn="旧域")
    await store.update_session("sid", stale)
    (statement,) = engine.statements
    written = set(statement.compile(dialect=postgresql.dialect()).params)
    assert "access_token" in written and "refresh_token" in written
    assert written.isdisjoint(COLUMNS)


async def test_fake_store_token_update_keeps_newer_shell_state() -> None:
    """替身与真实库一致：刷新期间用户刚做的 Persona 选择不被刷新写回的旧记录覆盖。"""
    store = FakeSessions()
    sid = await store.create_session(session_record())
    stale = await store.get_session(sid)
    assert stale is not None
    await store.update_shell_state(
        sid, persona_id="p2", persona_state="deferred", domain_fqn="质量"
    )
    await store.update_session(sid, replace(stale, access_token="refreshed"))
    got = await store.get_session(sid)
    assert got is not None
    assert got.access_token == "refreshed"
    assert (got.persona_id, got.persona_state, got.domain_fqn) == ("p2", "deferred", "质量")
