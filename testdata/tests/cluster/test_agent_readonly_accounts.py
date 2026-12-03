"""本地集群（make mock-data 之后）T067：Agent 只读查询账号只有 SELECT，限制设置生效。

宪法 VIII：只在测试环境存在。
"""

import asyncio

import asyncpg  # pyright: ignore[reportMissingTypeStubs]
import pymysql
import pytest

from mockfactory.agent_accounts import local_passwords
from mockfactory.load import local_targets

pytestmark = pytest.mark.cluster


def test_mes_agent_ro_is_read_only() -> None:
    passwords = local_passwords()
    with local_targets() as targets:
        assert targets.mes is not None
        conn = pymysql.connect(
            host=targets.mes["host"],
            port=targets.mes["port"],
            user="mes_agent_ro",
            password=passwords["mes_agent_ro"],
            database="mes",
        )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='mes'"
                )
                assert cur.fetchone() == (13,)
                for sql in (
                    "DELETE FROM operation_report",
                    "CREATE TABLE x (a INT)",
                    "DROP TABLE operation_report",
                ):
                    with pytest.raises(pymysql.err.MySQLError):
                        cur.execute(sql)
        finally:
            conn.close()


def test_qms_agent_ro_limits() -> None:
    passwords = local_passwords()

    async def check(dsn: str) -> None:
        conn = await asyncpg.connect(dsn, timeout=10)
        try:
            assert await conn.fetchval("SHOW default_transaction_read_only") == "on"
            assert await conn.fetchval("SHOW statement_timeout") == "30s"
            with pytest.raises(asyncpg.PostgresError):
                await conn.execute("CREATE TABLE x (a int)")
        finally:
            await conn.close()

    with local_targets() as targets:
        assert targets.qms is not None
        from urllib.parse import quote, urlparse

        admin = urlparse(targets.qms)
        dsn = admin._replace(
            netloc=(
                f"qms_agent_ro:{quote(passwords['qms_agent_ro'], safe='')}"
                f"@{admin.hostname}:{admin.port}"
            ),
            path="/qms",
        ).geturl()
        asyncio.run(check(dsn))
