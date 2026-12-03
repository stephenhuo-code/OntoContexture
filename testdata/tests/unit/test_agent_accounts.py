"""007 T071：Agent 只读查询账号的建号语句（测试环境，宪法 VIII）。"""

from mockfactory import agent_accounts as aa


def test_mysql_account_select_only() -> None:
    stmts = [s for s, _ in aa.mysql_statements("pw")]
    assert "CREATE USER IF NOT EXISTS 'mes_agent_ro'@'%%' IDENTIFIED BY %s" in stmts
    assert "GRANT SELECT ON `mes`.* TO 'mes_agent_ro'@'%'" in stmts
    assert not any("SHOW VIEW" in s or "INSERT" in s or "ALL PRIVILEGES" in s for s in stmts)
    # 密码只经参数绑定
    assert all("pw" not in s for s in stmts)


def test_postgres_role_limits() -> None:
    stmts = aa.postgres_role_statements("p'w")
    assert any(s.startswith('ALTER ROLE "qms_agent_ro" SET statement_timeout') for s in stmts)
    assert 'ALTER ROLE "qms_agent_ro" SET default_transaction_read_only = on' in stmts
    assert any("PASSWORD 'p''w'" in s for s in stmts)  # 单引号转义
    grants = aa.postgres_grant_statements()
    assert 'GRANT SELECT ON ALL TABLES IN SCHEMA public TO "qms_agent_ro"' in grants
    assert not any("INSERT" in g or "UPDATE" in g or "CREATE" in g.split(" ON ")[0] for g in grants)


def test_accounts_and_secret() -> None:
    assert aa.ACCOUNTS == ("mes_agent_ro", "qms_agent_ro")
    assert aa.SECRET == "mock-agent-readonly"
