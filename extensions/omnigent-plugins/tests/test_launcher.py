"""T028：自有启动模块复用官方入口的装配，只替换用户识别并包裹能力拦截中间件。"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

import pytest
from contexture_omnigent import launcher
from contexture_omnigent.auth import KeycloakAuthProvider
from contexture_omnigent.guard import Guard
from omnigent.server import auth as omni_auth

FAKE_ENTRYPOINT = textwrap.dedent(
    """
    from dataclasses import dataclass
    from typing import Any

    CALLS = []

    @dataclass
    class _BuiltApp:
        app: Any
        host: str
        port: int

    def build_app(resolved_config=None):
        from omnigent.server.auth import create_auth_provider
        provider = create_auth_provider()
        CALLS.append(("build", provider))
        return _BuiltApp(app="inner-app", host="0.0.0.0", port=8000)

    def main():
        built = build_app(None)
        CALLS.append(("main", built))
    """
)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    for key in ("OMNIGENT_LOCAL_SINGLE_USER", "OMNIGENT_AUTH_PROVIDER", "CTX_AGENT_POLICY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CTX_KEYCLOAK_ISSUER", "https://idp.example.com/realms/test")
    monkeypatch.setenv("CTX_RUNNER_TOKEN_SECRET", "r" * 40)
    config = tmp_path / "config.yaml"
    config.write_text("sandbox:\n  provider: kubernetes\n")
    monkeypatch.setenv("OMNIGENT_CONFIG", str(config))
    entry = tmp_path / "entrypoint.py"
    entry.write_text(FAKE_ENTRYPOINT)
    monkeypatch.setenv("CTX_OMNIGENT_ENTRYPOINT", str(entry))
    monkeypatch.setattr(omni_auth, "create_auth_provider", omni_auth.create_auth_provider)
    return tmp_path


def test_prepare_env_pins_provider(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    launcher.prepare_env(os.environ)
    assert os.environ["OMNIGENT_AUTH_PROVIDER"] == launcher.AUTH_PROVIDER_NAME
    assert "OMNIGENT_LOCAL_SINGLE_USER" not in os.environ


@pytest.mark.parametrize("value", ["1", "true", "yes"])
def test_single_user_refused(env: Path, monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    import os

    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", value)
    with pytest.raises(SystemExit):
        launcher.prepare_env(os.environ)


def test_admins_must_be_empty(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    (env / "config.yaml").write_text("admins: [someone]\n")
    with pytest.raises(SystemExit):
        launcher.prepare_env(os.environ)
    (env / "config.yaml").write_text("admins: []\n")
    launcher.prepare_env(os.environ)


def test_main_wires_provider_and_guard(env: Path) -> None:
    module = launcher.run()
    kinds = [c[0] for c in module.CALLS]
    assert kinds == ["build", "main"]
    provider = module.CALLS[0][1]
    assert isinstance(provider, KeycloakAuthProvider)
    built: Any = module.CALLS[1][1]
    assert isinstance(built.app, Guard)
    assert built.app.app == "inner-app"
    assert (built.host, built.port) == ("0.0.0.0", 8000)  # noqa: S104
    from omnigent.db.utils import builtin_agent_id

    assert built.app.agent_ids == frozenset({builtin_agent_id("genius")})


def test_missing_entrypoint(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CTX_OMNIGENT_ENTRYPOINT", str(env / "missing.py"))
    with pytest.raises(SystemExit):
        launcher.run()
