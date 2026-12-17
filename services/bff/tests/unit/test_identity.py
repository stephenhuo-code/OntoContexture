"""044：组路径 → OM 团队名、同步范围与组织校验（contracts/team-name-derivation.md、data-model）。"""

import pytest
from pydantic import ValidationError

from contexture_bff.identity import has_organization, in_scope, team_name
from contexture_bff.settings import BffSettings

ALIAS = "demo-factory"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/工厂/质检/QC-A", "demo-factory--工厂--质检--QC-A"),
        ("/工厂", "demo-factory--工厂"),
        ("/t044-工厂/质检 甲班", "demo-factory--t044-工厂--质检 甲班"),
    ],
)
def test_team_name_joins_alias_and_segments(path: str, expected: str) -> None:
    assert team_name(ALIAS, path) == expected


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/",
        "工厂/质检",  # 不是完整路径
        "/工厂/a::b",
        "/工厂/a>b",
        '/工厂/a"b',
        "/工厂/a\x01b",
        "/工厂//质检",  # 空段
        "/" + "长" * 300,
    ],
)
def test_team_name_rejects_invalid(path: str) -> None:
    assert team_name(ALIAS, path) is None


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("demo-factory--工厂--质检--QC-A", True),
        ("admin", True),
        ("ai-engineer", True),
        ("demo-factory", False),  # 组织根本身不在同步范围
        ("demo-factory-x", False),
        ("other-team", False),
        ("Organization", False),
    ],
)
def test_in_scope(name: str, expected: bool) -> None:
    assert in_scope(ALIAS, name) is expected


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ({"organization": ["demo-factory"]}, True),
        ({"organization": ["other", "demo-factory"]}, True),
        ({"organization": {"demo-factory": {"id": "x"}}}, True),
        ({"organization": ["other"]}, False),
        ({"organization": {"other": {}}}, False),
        ({"organization": []}, False),
        ({"organization": "demo-factory"}, False),  # 形状不符，不猜测
        ({}, False),
    ],
)
def test_has_organization(claims: dict[str, object], expected: bool) -> None:
    assert has_organization(claims, ALIAS) is expected


def test_settings_require_keycloak_organization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CTX_TENANT_ID", "local")
    monkeypatch.delenv("CTX_KEYCLOAK_ORGANIZATION", raising=False)
    with pytest.raises(ValidationError):
        BffSettings(_env_file=None)  # type: ignore[call-arg]


def test_settings_read_keycloak_organization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CTX_TENANT_ID", "local")
    monkeypatch.setenv("CTX_KEYCLOAK_ORGANIZATION", ALIAS)
    assert BffSettings(_env_file=None).keycloak_organization == ALIAS  # type: ignore[call-arg]
