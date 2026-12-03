"""007 测试环境：Agent 只读查询账号（contracts/agent-data-tools.md §1，宪法 VIII：不进入交付物）。

- `mes_agent_ro`：mock-mes 的 MySQL，只授库 `mes` 的 SELECT；
  超时由 Toolbox 连接参数 max_execution_time 设定。
- `qms_agent_ro`：mock-qms 的 PostgreSQL，只授 `qms` 的 SELECT；
  角色级 statement_timeout = 30s、只读事务。
密码在 Secret mock-sources/mock-agent-readonly（testdata/deploy/secrets.sh 生成）；
重复执行幂等（存在即重置密码）。
"""

import asyncio
import base64
import subprocess
from typing import Any
from urllib.parse import urlparse

import asyncpg  # pyright: ignore[reportMissingTypeStubs]
import pymysql

from mockfactory.load import kube_context_args

ACCOUNTS = ("mes_agent_ro", "qms_agent_ro")
SECRET = "mock-agent-readonly"  # noqa: S105 -- Kubernetes Secret 名称，不是密码


def mysql_statements(password: str) -> list[tuple[str, tuple[str, ...]]]:
    # 带参数执行时主机通配符须写作 %%；密码只经参数绑定
    return [
        ("CREATE USER IF NOT EXISTS 'mes_agent_ro'@'%%' IDENTIFIED BY %s", (password,)),
        ("ALTER USER 'mes_agent_ro'@'%%' IDENTIFIED BY %s", (password,)),
        ("GRANT SELECT ON `mes`.* TO 'mes_agent_ro'@'%'", ()),
    ]


def provision_mysql(admin: dict[str, Any], passwords: dict[str, str]) -> None:
    conn = pymysql.connect(**admin, charset="utf8mb4", autocommit=True, connect_timeout=5)
    try:
        with conn.cursor() as cur:
            for sql, params in mysql_statements(passwords["mes_agent_ro"]):
                cur.execute(sql, params or None)
    finally:
        conn.close()


def postgres_role_statements(password: str) -> list[str]:
    escaped = password.replace("'", "''")
    return [
        f"ALTER ROLE \"qms_agent_ro\" WITH LOGIN PASSWORD '{escaped}'",
        "ALTER ROLE \"qms_agent_ro\" SET statement_timeout = '30s'",
        'ALTER ROLE "qms_agent_ro" SET default_transaction_read_only = on',
    ]


def postgres_grant_statements() -> list[str]:
    return [
        'GRANT CONNECT ON DATABASE "qms" TO "qms_agent_ro"',
        'GRANT USAGE ON SCHEMA public TO "qms_agent_ro"',
        'GRANT SELECT ON ALL TABLES IN SCHEMA public TO "qms_agent_ro"',
    ]


async def _provision_postgres(admin_dsn: str, passwords: dict[str, str]) -> None:
    admin = await asyncpg.connect(admin_dsn, timeout=10)
    try:
        if not await admin.fetchval("SELECT 1 FROM pg_roles WHERE rolname='qms_agent_ro'"):
            await admin.execute('CREATE ROLE "qms_agent_ro" WITH LOGIN')
        for stmt in postgres_role_statements(passwords["qms_agent_ro"]):
            await admin.execute(stmt)
    finally:
        admin.terminate()
    qms = await asyncpg.connect(urlparse(admin_dsn)._replace(path="/qms").geturl(), timeout=10)
    try:
        for stmt in postgres_grant_statements():
            await qms.execute(stmt)
    finally:
        qms.terminate()


def provision_postgres(admin_dsn: str, passwords: dict[str, str]) -> None:
    asyncio.run(_provision_postgres(admin_dsn, passwords))


def local_passwords(context: str | None = None) -> dict[str, str]:
    out: dict[str, str] = {}
    for user in ACCOUNTS:
        key = user.replace("_", "-")
        raw = subprocess.run(  # noqa: S603
            [  # noqa: S607
                "kubectl",
                *(["--context", context] if context else kube_context_args()),
                "-n",
                "mock-sources",
                "get",
                "secret",
                SECRET,
                "-o",
                f"jsonpath={{.data.{key}}}",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        out[user] = base64.b64decode(raw).decode()
    return out
