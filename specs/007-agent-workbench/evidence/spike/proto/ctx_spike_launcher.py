"""007 实验原型（E1 / E6，不是生产代码）：自有启动模块。

- 复用官方 /app/entrypoint.py 的装配，只把身份提供器换成只信 Keycloak 签名令牌的 KeycloakAuthProvider；
- 在应用外层包一个 ASGI 拒绝中间件，对未开放能力返回 403。
生产实现见 tasks T024–T029（extensions/omnigent-plugins，测试先行）。
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from typing import Any

import jwt
from starlette.requests import HTTPConnection

sys.path.insert(0, "/app")
import entrypoint  # noqa: E402  官方入口模块，导入无副作用
from omnigent.server import auth as omni_auth  # noqa: E402

log = logging.getLogger("ctx-spike")

ISSUER = os.environ["CTX_KEYCLOAK_ISSUER"]
JWKS_URL = os.environ.get("CTX_KEYCLOAK_JWKS", f"{ISSUER}/protocol/openid-connect/certs")
AUDIENCE = os.environ.get("CTX_OMNIGENT_AUDIENCE", "contexture-omnigent")
# runner 回调令牌（AuthProvider.mint_runner_token 官方扩展点，E3 实测必需）：只有 Omnigent server 持有密钥
RUNNER_SECRET = os.environ["CTX_RUNNER_TOKEN_SECRET"]
RUNNER_ISSUER = "contexture-omnigent-runner"


class KeycloakAuthProvider(omni_auth.AuthProvider):
    """只从 Authorization: Bearer 中的 Keycloak 签名令牌识别用户；忽略一切身份头。"""

    def __init__(self) -> None:
        self._jwks = jwt.PyJWKClient(JWKS_URL, cache_keys=True, lifespan=300)

    def get_user_id(self, request: HTTPConnection) -> str | None:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            return None
        token = header[7:].strip()
        try:
            unverified = jwt.decode(token, options={"verify_signature": False})
        except Exception:  # noqa: BLE001
            return None
        if unverified.get("iss") == RUNNER_ISSUER:
            try:
                c = jwt.decode(token, RUNNER_SECRET, algorithms=["HS256"], audience=RUNNER_ISSUER,
                               issuer=RUNNER_ISSUER)
            except Exception as exc:  # noqa: BLE001
                log.info("runner token rejected: %s", type(exc).__name__)
                return None
            return str(c["sub"])
        try:
            key = self._jwks.get_signing_key_from_jwt(token).key
            claims: dict[str, Any] = jwt.decode(
                token, key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER
            )
        except Exception as exc:  # noqa: BLE001  任何校验失败都视为未登录
            log.info("token rejected: %s", type(exc).__name__)
            return None
        sub = claims.get("sub")
        return str(sub) if sub else None

    def mint_runner_token(self, user_id: str, ttl_seconds: int) -> str | None:
        import time
        now = int(time.time())
        return jwt.encode({"sub": user_id, "iss": RUNNER_ISSUER, "aud": RUNNER_ISSUER, "iat": now,
                           "exp": now + ttl_seconds}, RUNNER_SECRET, algorithm="HS256")


# v0.24.0 起改为允许清单（上游 0.18→0.24 新增 97 个接口，拒绝清单无法跟上）。
# 用户请求：只放行 contracts/omnigent-proxy.md §2 的路径；(方法集合, 路径正则)
_USER_ALLOW: list[tuple[set[str], str]] = [
    ({"GET"}, r"^/(health|api/version|\.well-known/omnigent\.json)$"),
    ({"GET"}, r"^/v1/(info|me)$"),
    ({"GET"}, r"^/v1/branding/logo/[^/]+$"),
    ({"GET"}, r"^/v1/agents$"),
    ({"GET", "POST"}, r"^/v1/sessions$"),
    ({"GET"}, r"^/v1/sessions/projects$"),
    ({"GET"}, r"^/v1/sessions/updates$"),
    ({"GET", "PATCH"}, r"^/v1/sessions/[^/]+$"),
    ({"GET"}, r"^/v1/sessions/[^/]+/(items|stream)$"),
    ({"POST"}, r"^/v1/sessions/[^/]+/events$"),
    ({"PUT"}, r"^/v1/sessions/[^/]+/read-state$"),
    ({"GET", "POST", "PATCH"}, r"^/v1/projects(/order|/[^/]+)?$"),
]
USER_ALLOW = [(m, re.compile(p)) for m, p in _USER_ALLOW]
# 托管主机回调（E3）：带启动令牌头，只放行 tunnel / credentials，令牌由 Omnigent 校验；BFF 剥离浏览器中的该头
HOST_CALLBACK = re.compile(r"^/v1/hosts/[^/]+/(tunnel|credentials/[^/]+)$")
RUNNER_CALLBACK = re.compile(r"^/v1/(runners/[^/]+(/.*)?|sessions/[^/]+/hooks/.*)$")
HOST_TOKEN_HEADER = b"x-omnigent-host-token"
RUNNER_PATHS_SEEN: set[str] = set()


def _is_runner_token(scope: dict[str, Any]) -> bool:
    for k, v in scope.get("headers", []):
        if k.lower() == b"authorization" and v[:7].lower() == b"bearer ":
            try:
                return jwt.decode(v[7:].decode(), options={"verify_signature": False}).get("iss") == RUNNER_ISSUER
            except Exception:  # noqa: BLE001
                return False
    return False


def _norm(path: str) -> str:
    return re.sub(r"/[0-9a-f]{32}|/runner_token_[0-9a-f]+|/[0-9a-f-]{36}", "/{id}", path)


# 会话创建：字段允许清单；只允许默认 Agent 与托管沙箱（E6：上游内置 Agent 无法关闭）
ALLOWED_AGENTS = {a.strip() for a in os.environ.get("CTX_ALLOWED_AGENTS", "genius").split(",") if a.strip()}
ALLOWED_CREATE_FIELDS = {"agent_id", "title", "host_type", "sandbox_provider", "project_id", "labels"}
ALLOWED_EVENT_TYPES = {"message", "interrupt"}


def _create_violation(body: bytes) -> str | None:
    from omnigent.db.utils import builtin_agent_id

    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return "invalid_json"
    if not isinstance(data, dict):
        return "invalid_json"
    extra = sorted(k for k, v in data.items() if k not in ALLOWED_CREATE_FIELDS and v not in (None, [], {}, ""))
    if extra:
        return f"field_not_allowed:{','.join(extra)}"
    if data.get("agent_id") not in {builtin_agent_id(n) for n in ALLOWED_AGENTS}:
        return "agent_not_allowed"
    if data.get("host_type") != "managed" or data.get("sandbox_provider") not in (None, "kubernetes"):
        return "host_type_not_allowed"
    return None


def _event_violation(body: bytes) -> str | None:
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return "invalid_json"
    events = data if isinstance(data, list) else [data]
    for e in events:
        if not isinstance(e, dict) or e.get("type") not in ALLOWED_EVENT_TYPES:
            return "event_type_not_allowed"
        if any(e.get(k) for k in ("tools", "model_override", "created_by")):
            return "event_field_not_allowed"
    return None


async def _deny(send: Any, scope: dict[str, Any], reason: str) -> None:
    log.info("guard deny %s %s: %s", scope.get("method", "WS"), scope.get("path"), reason)
    if scope["type"] == "websocket":
        await send({"type": "websocket.close", "code": 4403})
        return
    body = json.dumps({"code": "agent.capability_not_enabled", "message": "该能力本期未开放", "reason": reason}).encode()
    await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})


async def _read_body(receive: Any) -> bytes:
    chunks = []
    while True:
        msg = await receive()
        chunks.append(msg.get("body", b""))
        if not msg.get("more_body"):
            return b"".join(chunks)


class Guard:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        path: str = scope.get("path", "")
        method = scope.get("method", "GET")
        headers = {k.lower() for k, _ in scope.get("headers", [])}
        # runner 回调（contracts/omnigent-proxy.md §3 例外）：隧道以一次性绑定令牌认证，由 Omnigent 校验
        runner_callback = RUNNER_CALLBACK.match(path) is not None
        if HOST_TOKEN_HEADER in headers or runner_callback or _is_runner_token(scope):
            key = f"{method} {_norm(path)}"
            if key not in RUNNER_PATHS_SEEN:
                RUNNER_PATHS_SEEN.add(key)
                log.info("runner path %s", key)
            await self.app(scope, receive, send)
            return
        if not any(method in m and p.match(path) for m, p in USER_ALLOW):
            await _deny(send, scope, "path_not_allowed")
            return
        check = None
        if method == "POST" and path.rstrip("/") == "/v1/sessions":
            check = _create_violation
        elif method == "POST" and path.endswith("/events"):
            check = _event_violation
        if check is None:
            await self.app(scope, receive, send)
            return
        body = await _read_body(receive)
        reason = check(body)
        if reason:
            await _deny(send, scope, reason)
            return
        sent = False

        async def replay() -> dict[str, Any]:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def main() -> None:
    if os.environ.get("OMNIGENT_LOCAL_SINGLE_USER"):
        raise SystemExit("OMNIGENT_LOCAL_SINGLE_USER 不得开启")
    omni_auth.create_auth_provider = KeycloakAuthProvider  # type: ignore[assignment]
    original = entrypoint.build_app

    def build_app(resolved: Any = None) -> Any:
        built = original(resolved)
        return entrypoint._BuiltApp(app=Guard(built.app), host=built.host, port=built.port)

    entrypoint.build_app = build_app  # type: ignore[assignment]
    entrypoint.main()


if __name__ == "__main__":
    main()
