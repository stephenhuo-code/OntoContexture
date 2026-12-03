"""T028：Omnigent server 镜像 + 织境启动模块的容器集成测试（research E1）。

用与部署同版本的镜像（``CTX_OMNIGENT_SERVER_IMAGE``，DOCR 中的 ``omnigent-server:v0.24.0-ctx.1``），
配 Keycloak 26.8.0（导入织境配置）与 postgres:17，按 Helm Chart 的启动方式运行
``python -m contexture_omnigent.launcher``，验证 E1：
- Keycloak 交换后受众为 contexture-omnigent 的令牌识别为正确用户；
- 无令牌、签名无效、受众不符被拒（未退回单用户模式）；
- 两个用户的会话互不可见；
- 拦截中间件对拒绝清单（HTTP 与 WebSocket）返回 403 / 拒绝握手，会话创建只允许 Genius；
- 本服务签发的 runner 令牌在回调路径上被接受、在用户路径上被拒。

镜像在私有仓库：集群内工具箱以 docr-pull 凭证拉取（tools/cloud/lib/toolbox.sh）；未提供镜像时跳过
（GitHub CI 没有仓库凭证，由 make cloud-test 运行）。
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from support.keycloak import (
    BFF_SECRET,
    REALM,
    Admin,
    KeycloakEnv,
    audiences,
    import_config,
    jwt_claims,
    keycloak,
    login,
)
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect

pytestmark = pytest.mark.integration

IMAGE = os.environ.get("CTX_OMNIGENT_SERVER_IMAGE", "")
ROOT = Path(__file__).resolve().parents[4]
PUBLIC_URL = "http://localhost:8080"
REDIRECT_URI = f"{PUBLIC_URL}/bff/v1/auth/callback"
AUDIENCE = "contexture-omnigent"
RUNNER_ISSUER = "contexture-omnigent-runner"
RUNNER_SECRET = "t028-runner-secret-" + "x" * 32
PG_IMAGE = "postgres:17"


def _config_dir(temporary: Path) -> Path:
    """按 Chart 的 configmap 渲染 Omnigent 配置（不启用托管沙箱：本测试不启动 runner）。"""
    conf = temporary / "omnigent"
    conf.mkdir()
    # 与 chart 相同的沙箱段：拦截层只允许 managed 会话；创建请求先返回、沙箱在后台启动
    # （容器内没有集群，后台启动失败不影响会话记录与归属检查；runner 由集群测试覆盖）
    (conf / "config.yaml").write_text(
        'branding:\n  app_name: "织境 Agent 工作台"\n'
        "sandbox:\n  provider: kubernetes\n  server_url: http://omnigent:8000\n"
        "  kubernetes:\n    namespace: omnigent-sandboxes\n    secret_name: omnigent-creds\n"
        f"    service_account: omnigent-runner\n    image: {IMAGE}\n"
    )
    agent = (ROOT / "extensions/omnigent-plugins/agents/genius/agent.yaml").read_text()
    for marker, value in {
        "@@CTX_GATEWAY_MCP_URL@@": "http://gateway.invalid/mcp",
        "@@CTX_GATEWAY_OM_MCP_URL@@": "http://gateway.invalid/om-mcp",
        "@@CTX_MODEL_NAME@@": "test-model",
    }.items():
        agent = agent.replace(marker, value)
    (conf / "genius.yaml").write_text(agent)
    policy = ROOT / "contracts/agent/omnigent-proxy-policy.yaml"
    (conf / "omnigent-proxy-policy.yaml").write_text(policy.read_text())
    conf.chmod(0o755)
    for f in conf.iterdir():
        f.chmod(0o644)
    return conf


@pytest.fixture(scope="module")
def stack() -> Iterator[tuple[KeycloakEnv, Admin, str]]:
    if not IMAGE:
        pytest.skip(
            "未提供 CTX_OMNIGENT_SERVER_IMAGE（私有仓库镜像，"
            "由 make cloud-test 在集群工具箱中运行）"
        )
    with keycloak() as env, TemporaryDirectory(prefix="ctx-omnigent-") as temporary:
        admin = Admin(env.base_url)
        admin.create_realm()
        import_config(env, PUBLIC_URL)
        conf = _config_dir(Path(temporary))
        pg = (
            DockerContainer(PG_IMAGE)
            .with_network(env.network)
            .with_network_aliases("pg")
            .with_env("POSTGRES_USER", "omnigent")
            .with_env("POSTGRES_PASSWORD", "omnigent")
            .with_env("POSTGRES_DB", "omnigent")
            .waiting_for(
                LogMessageWaitStrategy(
                    "database system is ready to accept connections"
                ).with_startup_timeout(120)
            )
        )
        with pg:
            time.sleep(2)  # postgres 镜像初始化时会重启一次
            server = (
                DockerContainer(IMAGE)
                .with_network(env.network)
                .with_volume_mapping(str(conf), "/etc/omnigent", "ro")
                .with_command("python -m contexture_omnigent.launcher")
                .with_exposed_ports(8000)
            )
            for key, value in {
                "DATABASE_URL": "postgresql+psycopg://omnigent:omnigent@pg:5432/omnigent",
                "ARTIFACT_DIR": "/tmp/artifacts",  # noqa: S108 - 容器内的临时工件目录
                "OMNIGENT_CONFIG": "/etc/omnigent/config.yaml",
                "OMNIGENT_SHARING_MODE": "off",
                "OMNIGENT_PUBLIC_SHARING": "0",
                "OMNIGENT_DEFAULT_PUBLIC_SESSIONS": "0",
                "OMNIGENT_BUILTIN_AGENT_DIRS": "/etc/omnigent/genius.yaml",
                "OMNIGENT_SEEDED_AGENTS": "",
                "CTX_AGENT_POLICY": "/etc/omnigent/omnigent-proxy-policy.yaml",
                # 令牌的 iss 是测试进程访问 Keycloak 的地址；JWKS 在容器网络内取
                "CTX_KEYCLOAK_ISSUER": env.issuer,
                "CTX_KEYCLOAK_JWKS": (
                    f"http://keycloak:8080/realms/{REALM}/protocol/openid-connect/certs"
                ),
                "CTX_OMNIGENT_AUDIENCE": AUDIENCE,
                "CTX_RUNNER_TOKEN_SECRET": RUNNER_SECRET,
                "CTX_GATEWAY_LLM_URL": "http://gateway.invalid/v1",
                "CTX_GATEWAY_LLM_KEY": "test-key",
            }.items():
                server = server.with_env(key, value)
            with server:
                base = f"http://{server.get_container_host_ip()}:{server.get_exposed_port(8000)}"
                _wait_healthy(base, server)
                yield env, admin, base


def _wait_healthy(base: str, server: DockerContainer) -> None:
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{base}/health", timeout=5).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        status = server.get_wrapped_container()
        status.reload()
        if status.status == "exited":
            break
        time.sleep(2)
    logs = server.get_wrapped_container().logs().decode(errors="replace")
    pytest.fail(f"Omnigent server 未就绪：\n{logs[-4000:]}")


def omnigent_token(env: KeycloakEnv, username: str) -> str:
    """与 BFF 相同：登录后以 contexture-bff 交换为 contexture-omnigent 受众的令牌。"""
    user = login(env, username, username, REDIRECT_URI)["access_token"]
    resp = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "client_id": "contexture-bff",
            "client_secret": BFF_SECRET,
            "subject_token": user,
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": AUDIENCE,
        },
    )
    assert resp.status_code == 200, resp.text
    token = str(resp.json()["access_token"])
    assert audiences(jwt_claims(token)) == [AUDIENCE]
    return token


def client(base: str, token: str | None) -> httpx.Client:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.Client(base_url=base, headers=headers, timeout=30)


def genius_id(http: httpx.Client) -> str:
    resp = http.get("/v1/agents", params={"limit": 1000})
    assert resp.status_code == 200, resp.text
    agents = resp.json()["data"]
    assert [a["name"] for a in agents] == ["genius"], "只应列出 Genius（上游内置 Agent 已隐藏）"
    return str(agents[0]["id"])


def assert_unidentified(http: httpx.Client) -> None:
    """识别不出用户：上游 /v1/me 在非 OIDC 模式按设计返回 200 与 user_id=null（不是单用户身份），
    需要用户的接口返回 401。"""
    me = http.get("/v1/me")
    assert me.status_code == 200 and me.json().get("user_id") is None, me.text
    sessions = http.get("/v1/sessions")
    assert sessions.status_code == 401, sessions.text


def forged(claims: dict[str, Any]) -> str:
    """结构与 Keycloak 令牌相同、但以测试自生成的 RSA 密钥签名（kid 不在 JWKS 中）。"""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "forged"})


def test_keycloak_token_identifies_user(stack: tuple[KeycloakEnv, Admin, str]) -> None:
    env, admin, base = stack
    me = client(base, omnigent_token(env, "user1")).get("/v1/me")
    assert me.status_code == 200, me.text
    assert admin.user_id("user1") in json.dumps(me.json())


def test_rejects_missing_forged_and_wrong_audience_tokens(
    stack: tuple[KeycloakEnv, Admin, str],
) -> None:
    env, _, base = stack
    good = jwt_claims(omnigent_token(env, "user1"))
    # 无令牌：未退回单用户模式
    assert_unidentified(client(base, None))
    assert_unidentified(client(base, forged(good)))
    # 受众不符：BFF 交换给 OM 的令牌（受众不含 contexture-omnigent）必须拒绝
    user = login(env, "user1", "user1", REDIRECT_URI)["access_token"]
    om = httpx.post(
        f"{env.oidc}/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "client_id": "contexture-bff",
            "client_secret": BFF_SECRET,
            "subject_token": user,
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": "contexture-openmetadata",
        },
    )
    assert om.status_code == 200, om.text
    assert_unidentified(client(base, om.json()["access_token"]))
    # 身份头不被信任
    spoof = httpx.Client(
        base_url=base,
        headers={"X-Forwarded-Email": "user1@example.com", "X-Auth-Request-User": "user1"},
        timeout=30,
    )
    assert_unidentified(spoof)


def test_sessions_are_isolated_between_users(stack: tuple[KeycloakEnv, Admin, str]) -> None:
    env, _, base = stack
    user1 = client(base, omnigent_token(env, "user1"))
    engineer = client(base, omnigent_token(env, "engineer1"))
    created = user1.post(
        "/v1/sessions",
        json={"agent_id": genius_id(user1), "title": "T028 隔离", "host_type": "managed"},
    )
    assert created.status_code in (200, 201), created.text
    sid = created.json()["id"]
    assert user1.get(f"/v1/sessions/{sid}").status_code == 200
    for resp in (engineer.get(f"/v1/sessions/{sid}"), engineer.get(f"/v1/sessions/{sid}/items")):
        assert resp.status_code in (403, 404), resp.text
    listed = engineer.get("/v1/sessions").json()
    assert sid not in json.dumps(listed)


def test_guard_denies_capabilities_not_enabled(stack: tuple[KeycloakEnv, Admin, str]) -> None:
    env, _, base = stack
    token = omnigent_token(env, "user1")
    http = client(base, token)
    for path in ("/v1/hosts", "/v1/scheduled-tasks", "/v1/sessions/s1/resources/terminals"):
        resp = http.get(path)
        assert resp.status_code == 403, (path, resp.text)
        assert "agent.capability_not_enabled" in resp.text
    # 会话创建只允许 Genius
    other = http.post("/v1/sessions", json={"agent_id": "not-genius", "host_type": "managed"})
    assert other.status_code == 403, other.text
    # WebSocket：拒绝清单中的隧道在握手阶段被拒
    ws_url = base.replace("http://", "ws://") + "/v1/hosts/h1/tunnel"
    with (
        pytest.raises(InvalidStatus) as denied,
        connect(ws_url, additional_headers={"Authorization": f"Bearer {token}"}),
    ):
        pass
    assert denied.value.response.status_code == 403


def runner_token(sub: str, *, secret: str = RUNNER_SECRET) -> str:
    now = int(time.time())
    claims = {"sub": sub, "iss": RUNNER_ISSUER, "aud": RUNNER_ISSUER, "iat": now, "exp": now + 300}
    return jwt.encode(claims, secret, algorithm="HS256")


def test_runner_token_only_on_callback_paths(stack: tuple[KeycloakEnv, Admin, str]) -> None:
    _, admin, base = stack
    sub = admin.user_id("user1")
    # 用户路径：runner 令牌不在回调清单内，中间件拒绝
    assert client(base, runner_token(sub)).get("/v1/hosts").status_code == 403
    # 伪造密钥签名的 runner 令牌：身份识别失败
    bad = client(base, runner_token(sub, secret="w" * 40)).get("/v1/sessions")
    assert bad.status_code in (401, 403), bad.text


def test_single_user_mode_is_refused_at_startup(stack: tuple[KeycloakEnv, Admin, str]) -> None:
    """``OMNIGENT_LOCAL_SINGLE_USER`` 开启时启动模块拒绝启动（同一镜像、同一启动命令）。"""
    env, _, _ = stack
    probe = (
        DockerContainer(IMAGE)
        .with_network(env.network)
        .with_command("python -m contexture_omnigent.launcher")
        .with_env("OMNIGENT_LOCAL_SINGLE_USER", "1")
        .with_env("CTX_KEYCLOAK_ISSUER", env.issuer)
        .with_env("CTX_RUNNER_TOKEN_SECRET", RUNNER_SECRET)
    )
    with probe:
        wrapped = probe.get_wrapped_container()
        result = wrapped.wait(timeout=120)
        logs = wrapped.logs().decode(errors="replace")
    assert result["StatusCode"] != 0, logs
    assert "OMNIGENT_LOCAL_SINGLE_USER" in logs
