"""contracts/agent/omnigent-proxy-policy.yaml 的匹配与检查（007 T020）。"""

import json

import pytest

from contexture_core.agent_policy import AgentPolicy, template_regex

AGENT_ID = "a" * 32


@pytest.fixture(scope="module")
def policy() -> AgentPolicy:
    return AgentPolicy.load()


def test_template_regex() -> None:
    assert template_regex("/v1/sessions/{session_id}").match("/v1/sessions/abc")
    assert not template_regex("/v1/sessions/{session_id}").match("/v1/sessions/abc/items")
    assert template_regex("/v1/sessions/{id}/hooks/{hook:path}").match("/v1/sessions/s/hooks/a/b")
    assert not template_regex("/v1/sessions/{id}/hooks/{hook:path}").match("/v1/sessions/s/hooks/")
    assert template_regex("/.well-known/omnigent.json").match("/.well-known/omnigent.json")
    assert not template_regex("/.well-known/omnigent.json").match("/.well-known/omnigentXjson")


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/info"),
        ("GET", "/v1/agents"),
        ("POST", "/v1/sessions"),
        ("GET", "/v1/sessions/s1/items"),
        ("POST", "/v1/sessions/s1/events"),
        ("WS", "/v1/sessions/updates"),
        ("PUT", "/v1/projects/order"),
        ("PUT", "/v1/sessions/s1/read-state"),
    ],
)
def test_user_allow(policy: AgentPolicy, method: str, path: str) -> None:
    assert policy.match_user(method, path) is not None


def test_deny_examples_not_user_allowed(policy: AgentPolicy) -> None:
    assert policy.deny_examples
    for case in policy.deny_examples:
        assert policy.match_user(case["method"], case["path"]) is None, case


def test_method_matters(policy: AgentPolicy) -> None:
    assert policy.match_user("DELETE", "/v1/sessions/s1") is None
    assert policy.match_user("WS", "/v1/sessions/s1/stream") is None  # 只有 HTTP（SSE）
    assert policy.match_user("POST", "/v1/agents") is None


def test_rules_attached(policy: AgentPolicy) -> None:
    assert policy.match_user("POST", "/v1/sessions").body_rule == "session_create"  # type: ignore[union-attr]
    assert policy.match_user("GET", "/v1/agents").response_filter == "agents"  # type: ignore[union-attr]


def test_callbacks(policy: AgentPolicy) -> None:
    assert policy.match_callback("runner_binding", "WS", "/v1/runners/r1/tunnel")
    assert policy.match_callback(
        "runner_binding", "POST", "/v1/sessions/s1/hooks/permission-request"
    )
    assert policy.match_callback("host_token", "WS", "/v1/hosts/h1/tunnel")
    assert policy.match_callback("host_token", "GET", "/v1/hosts/h1/credentials/github")
    assert not policy.match_callback("host_token", "GET", "/v1/hosts/h1/filesystem")
    assert policy.match_callback("runner_token", "POST", "/v1/sessions/s1/mcp")
    assert not policy.match_callback("runner_token", "GET", "/v1/scheduled-tasks")


def body(**kw: object) -> bytes:
    return json.dumps(kw).encode()


def test_session_create(policy: AgentPolicy) -> None:
    ok = body(agent_id=AGENT_ID, title="t", host_type="managed", sandbox_provider="kubernetes")
    assert policy.check_body("session_create", ok, agent_ids=[AGENT_ID]) is None
    assert (
        policy.check_body(
            "session_create", body(agent_id=AGENT_ID, host_type="managed"), agent_ids=[AGENT_ID]
        )
        is None
    )
    assert (
        policy.check_body(
            "session_create", body(agent_id="b" * 32, host_type="managed"), agent_ids=[AGENT_ID]
        )
        == "agent_not_allowed"
    )
    assert (
        policy.check_body(
            "session_create", body(agent_id=AGENT_ID, host_type="local"), agent_ids=[AGENT_ID]
        )
        == "host_type_not_allowed"
    )
    assert (
        policy.check_body(
            "session_create",
            body(agent_id=AGENT_ID, host_type="managed", sandbox_provider="modal"),
            agent_ids=[AGENT_ID],
        )
        == "sandbox_provider_not_allowed"
    )
    for extra in ("host_id", "workspace", "git", "agent_bundle", "initial_items"):
        reason = policy.check_body(
            "session_create",
            body(agent_id=AGENT_ID, host_type="managed", **{extra: "x"}),
            agent_ids=[AGENT_ID],
        )
        assert reason == f"field_not_allowed:{extra}"
    # 空值视为未提供
    assert (
        policy.check_body(
            "session_create",
            body(agent_id=AGENT_ID, host_type="managed", host_id=None),
            agent_ids=[AGENT_ID],
        )
        is None
    )
    assert policy.check_body("session_create", b"[1]", agent_ids=[AGENT_ID]) == "invalid_json"
    assert policy.check_body("session_create", b"{", agent_ids=[AGENT_ID]) == "invalid_json"


def test_session_patch(policy: AgentPolicy) -> None:
    assert policy.check_body("session_patch", body(title="x", archived=True)) is None
    assert policy.check_body("session_patch", body(owner="u2")) == "field_not_allowed:owner"


def test_events(policy: AgentPolicy) -> None:
    assert policy.check_body("events", body(type="message", data={"text": "hi"})) is None
    assert policy.check_body("events", json.dumps([{"type": "interrupt"}]).encode()) is None
    assert policy.check_body("events", body(type="terminal_input")) == "event_type_not_allowed"
    assert (
        policy.check_body("events", body(type="message", tools=["x"])) == "event_field_not_allowed"
    )
    assert (
        policy.check_body("events", body(type="message", model_override="m"))
        == "event_field_not_allowed"
    )
    assert policy.check_body("events", b"[1]") == "event_type_not_allowed"


def test_filter_agents(policy: AgentPolicy) -> None:
    payload = {"data": [{"name": "genius"}, {"name": "polly"}, "junk"], "has_more": False}
    assert policy.filter_agents(payload) == {"data": [{"name": "genius"}], "has_more": False}
    assert policy.filter_agents([1]) == [1]


def test_headers(policy: AgentPolicy) -> None:
    for h in (
        "Authorization",
        "Cookie",
        "X-Omnigent-Host-Token",
        "X-Forwarded-Email",
        "x-auth-request-user",
    ):
        assert not policy.keep_header(h)
    for h in ("Accept", "Content-Type", "traceparent", "Last-Event-ID"):
        assert policy.keep_header(h)


def test_agent_names(policy: AgentPolicy) -> None:
    assert policy.agent_names() == frozenset({"genius"})
    assert policy.deny_code == "agent.capability_not_enabled"
    assert policy.host_token_header == "x-omnigent-host-token"
    assert policy.runner_token_issuer == "contexture-omnigent-runner"
