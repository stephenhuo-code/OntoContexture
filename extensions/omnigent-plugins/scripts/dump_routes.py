"""导出 Omnigent server 的真实路由表（007 T021）。

升级 Omnigent 时重新生成并评审差异（omnigent-proxy.md §5）。

用官方入口 deploy/docker/entrypoint.py 的装配在临时 SQLite 上构建应用，
列出全部 HTTP 与 WebSocket 路由。
用法（在 extensions/omnigent-plugins 的 uv 环境中）：
  uv run python scripts/dump_routes.py <entrypoint.py> <输出 JSON>
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path


def walk(items: object, prefix: str, out: set[tuple[str, str]]) -> None:
    """展开 Mount / 子应用，收集（方法, 完整路径）；WebSocket 路由的方法记为 WS。"""
    for route in items:  # type: ignore[attr-defined]
        if type(route).__name__ == "_IncludedRouter":  # FastAPI 0.16x 的延迟 include_router
            ws_prefix = prefix + route.include_context.prefix  # WebSocket 的有效上下文不带完整路径
            for e in list(route.effective_candidates()) + list(
                route.effective_low_priority_routes()
            ):
                original = getattr(e, "original_route", e)
                if "WebSocket" in type(original).__name__:
                    out.add(("WS", ws_prefix + original.path))
                else:
                    walk([e], prefix, out)
            continue
        path = prefix + str(getattr(route, "path", ""))
        children = getattr(route, "routes", None)
        if children is None and hasattr(getattr(route, "app", None), "routes"):
            children = route.app.routes
        methods = getattr(route, "methods", None)
        if children is not None and methods is None and type(route).__name__ in ("Mount", "Host"):
            walk(children, path, out)
        elif "WebSocket" in type(getattr(route, "original_route", route)).__name__:
            out.add(("WS", path))
        elif methods:
            out.update((m, path) for m in methods if m not in ("HEAD", "OPTIONS"))


def main(entrypoint_path: str, output: str) -> None:
    work = Path(tempfile.mkdtemp())
    os.environ.update(
        {
            "DATABASE_URL": f"sqlite:///{work / 'omnigent.db'}",
            "ARTIFACT_DIR": str(work / "artifacts"),
            "OMNIGENT_AUTH_PROVIDER": "header",
        }
    )
    spec = importlib.util.spec_from_file_location("omnigent_entrypoint", entrypoint_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"无法加载 {entrypoint_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    resolved = module._resolve_config()
    module.run_migrations(resolved.database_url)
    app = module.build_app(resolved).app
    from importlib.metadata import version

    from starlette.testclient import TestClient

    routes: set[tuple[str, str]] = set()
    with TestClient(app):  # 部分路由在启动阶段才注册
        walk(app.routes, "", routes)
    payload = {
        "omnigent_version": version("omnigent"),
        "routes": [{"method": m, "path": p} for m, p in sorted(routes, key=lambda r: (r[1], r[0]))],
    }
    Path(output).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"{len(payload['routes'])} routes -> {output}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
