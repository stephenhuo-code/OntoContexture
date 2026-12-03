"""织境 Omnigent server 启动模块（007 T029）。

复用官方镜像中的入口 ``/app/entrypoint.py``（配置解析、迁移、存储装配、uvicorn 启动），
只做两处替换：
- 用户识别换成 :class:`KeycloakAuthProvider`（官方扩展点 ``AuthProvider``）；
- 应用外层包裹能力拦截中间件 :class:`Guard`（ASGI 包装）。
启动前固定认证来源，防止官方入口在未配置认证时退回单用户模式；``admins`` 必须为空。
"""

from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
from collections.abc import MutableMapping
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

DEFAULT_ENTRYPOINT = "/app/entrypoint.py"
AUTH_PROVIDER_NAME = "contexture-keycloak"
_TRUTHY = {"1", "true", "yes", "on"}


def prepare_env(environ: MutableMapping[str, str]) -> None:
    if environ.get("OMNIGENT_LOCAL_SINGLE_USER", "").strip().lower() in _TRUTHY:
        raise SystemExit("OMNIGENT_LOCAL_SINGLE_USER 不得开启（织境部署是多用户服务）")
    environ.pop("OMNIGENT_LOCAL_SINGLE_USER", None)
    # 显式认证来源：官方入口只在未指定时设置单用户标记；实际的提供器由 install() 替换
    environ["OMNIGENT_AUTH_PROVIDER"] = AUTH_PROVIDER_NAME
    config_path = environ.get("OMNIGENT_CONFIG")
    if config_path and Path(config_path).is_file():
        cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
        if cfg.get("admins"):
            raise SystemExit("Omnigent 配置中的 admins 必须为空（织境不开放 Omnigent 管理员）")


def load_entrypoint(path: str) -> ModuleType:
    if not Path(path).is_file():
        raise SystemExit(f"找不到官方入口 {path}")
    spec = importlib.util.spec_from_file_location("omnigent_official_entrypoint", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"无法加载官方入口 {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def install(entrypoint: ModuleType) -> None:
    from omnigent.db.utils import builtin_agent_id
    from omnigent.server import auth as omni_auth

    from contexture_omnigent.auth import KeycloakAuthProvider
    from contexture_omnigent.guard import Guard

    provider = KeycloakAuthProvider.from_env()
    omni_auth.create_auth_provider = lambda: provider  # type: ignore[assignment]
    original = entrypoint.build_app

    def build_app(resolved_config: Any = None) -> Any:
        built = original(resolved_config)
        return dataclasses.replace(
            built, app=Guard.from_env(built.app, resolve_agent_id=builtin_agent_id)
        )

    entrypoint.build_app = build_app  # type: ignore[attr-defined]


def run() -> ModuleType:
    prepare_env(os.environ)
    entrypoint = load_entrypoint(os.environ.get("CTX_OMNIGENT_ENTRYPOINT") or DEFAULT_ENTRYPOINT)
    install(entrypoint)
    entrypoint.main()
    return entrypoint


if __name__ == "__main__":  # pragma: no cover
    run()
