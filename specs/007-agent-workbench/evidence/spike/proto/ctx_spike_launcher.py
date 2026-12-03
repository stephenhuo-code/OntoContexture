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


# 拒绝清单（contracts/omnigent-proxy.md §3 的实验子集）；runner 回调路径放行
# contracts/omnigent-proxy.md §3；(方法集合或 None=全部方法, 路径正则)
_DEFAULT_DENY: list[tuple[set[str] | None, str]] = [
    (None, r"^/v1/sessions/[^/]+/resources/(terminals|environments|files|github)"),
    (None, r"^/v1/scheduled-tasks"),
    (None, r"^/v1/hosts"),
    (None, r"^/v1/sessions/[^/]+/(permissions|owner)"),
    (None, r"^/v1/sharing"),
    ({"PUT", "POST", "PATCH", "DELETE"}, r"^/v1/sessions/[^/]+/agent/?$"),
    (None, r"^/v1/sessions/[^/]+/agent/mcp-servers"),
    (None, r"^/v1/sessions/[^/]+/mcp"),
    (None, r"^/v1/sessions/[^/]+/(fork|switch-agent)"),
    (None, r"^/v1/(sessions/[^/]+/)?canvas"),
    ({"POST", "PUT", "PATCH", "DELETE"}, r"^/v1/agents"),
]
DENY = [(m, re.compile(p)) for m, p in _DEFAULT_DENY]
# 托管沙箱主机的回调（E3 实测）：带启动令牌头的 tunnel / credentials 请求放行，令牌由 Omnigent 校验；
# 浏览器请求中的该头由 BFF 剥离（contracts/omnigent-proxy.md 需补充）
HOST_CALLBACK = re.compile(r"^/v1/hosts/[^/]+/(tunnel|credentials/[^/]+)$")
HOST_TOKEN_HEADER = b"x-omnigent-host-token"
# runner 经 server 的会话 MCP 代理调用工具（E3 实测）：只放行 runner 令牌，浏览器 / 用户令牌仍拒绝
RUNNER_MCP = re.compile(r"^/v1/sessions/[^/]+/mcp$")


def _is_runner_token(scope: dict[str, Any]) -> bool:
    for k, v in scope.get("headers", []):
        if k.lower() == b"authorization" and v[:7].lower() == b"bearer ":
            try:
                return jwt.decode(v[7:].decode(), options={"verify_signature": False}).get("iss") == RUNNER_ISSUER
            except Exception:  # noqa: BLE001
                return False
    return False


# 会话创建只允许默认 Agent、托管沙箱，不允许指定主机 / 工作区（E6 实测：上游 16 个内置 Agent 无法关闭）
ALLOWED_AGENTS = {a.strip() for a in os.environ.get("CTX_ALLOWED_AGENTS", "genius").split(",") if a.strip()}
FORBIDDEN_CREATE_FIELDS = ("host_id", "workspace", "workspaces", "git", "agent_bundle", "initial_items")


def _create_violation(body: bytes) -> str | None:
    from omnigent.db.utils import builtin_agent_id

    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return "invalid_json"
    if not isinstance(data, dict):
        return "invalid_json"
    if data.get("agent_id") not in {builtin_agent_id(n) for n in ALLOWED_AGENTS}:
        return "agent_not_allowed"
    if data.get("host_type") != "managed":
        return "host_type_not_allowed"
    for f in FORBIDDEN_CREATE_FIELDS:
        if data.get(f):
            return f"field_not_allowed:{f}"
    return None


async def _deny(send: Any, reason: str) -> None:
    body = json.dumps({"code": "agent.capability_not_enabled", "message": "该能力本期未开放", "reason": reason}).encode()
    await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})


class Guard:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] in ("http", "websocket"):
            path: str = scope.get("path", "")
            method = scope.get("method", "GET")
            host_callback = HOST_CALLBACK.match(path) and any(
                k.lower() == HOST_TOKEN_HEADER for k, _ in scope.get("headers", [])
            )
            runner_mcp = bool(RUNNER_MCP.match(path)) and _is_runner_token(scope)
            denied = not host_callback and not runner_mcp and any(
                (m is None or method in m) and p.search(path) for m, p in DENY
            )
            if denied:
                log.info("guard deny %s %s", method, path)
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 4403})
                    return
                body = json.dumps(
                    {"code": "agent.capability_not_enabled", "message": "该能力本期未开放"}
                ).encode()
                await send(
                    {
                        "type": "http.response.start",
                        "status": 403,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        if scope["type"] == "http" and scope.get("method") == "POST" and scope.get("path", "").rstrip("/") == "/v1/sessions":
            chunks = []
            while True:
                msg = await receive()
                chunks.append(msg.get("body", b""))
                if not msg.get("more_body"):
                    break
            body = b"".join(chunks)
            reason = _create_violation(body)
            if reason:
                log.info("guard deny session create: %s", reason)
                await _deny(send, reason)
                return
            sent = False

            async def replay() -> dict[str, Any]:
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, replay, send)
            return
        await self.app(scope, receive, send)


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
