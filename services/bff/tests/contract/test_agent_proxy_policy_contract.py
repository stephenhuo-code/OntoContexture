"""007 T021：共享代理策略与 Omnigent 真实路由一致（contracts/agent/、omnigent-proxy.md §5）。"""

import json
import re
from pathlib import Path

import pytest
import yaml

from contexture_core.agent_policy import AgentPolicy, template_regex

ROOT = Path(__file__).resolve().parents[4]
POLICY_FILE = ROOT / "contracts" / "agent" / "omnigent-proxy-policy.yaml"
ROUTES = json.loads((ROOT / "contracts" / "agent" / "omnigent-routes.json").read_text())
UPSTREAM = yaml.safe_load((ROOT / "third_party" / "omnigent" / "UPSTREAM.yaml").read_text())
RAW = yaml.safe_load(POLICY_FILE.read_text())
POLICY = AgentPolicy(RAW)


def _norm(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


REAL = {(r["method"], _norm(r["path"])) for r in ROUTES["routes"]}


def _entries() -> list[tuple[str, str, str]]:
    out = [("user_allow", m, e["path"]) for e in RAW["user_allow"] for m in e["methods"]]
    for kind in ("runner_binding", "host_token", "runner_token"):
        out += [(kind, m, e["path"]) for e in RAW["callbacks"][kind] for m in e["methods"]]
    return out


def test_versions_pinned() -> None:
    assert (
        UPSTREAM["upstream"]["tag"] == RAW["omnigent_version"] == f"v{ROUTES['omnigent_version']}"
    )


@pytest.mark.parametrize(("section", "method", "path"), _entries(), ids=lambda v: str(v))
def test_policy_paths_are_real_routes(section: str, method: str, path: str) -> None:
    if ":path}" in path:
        pattern = template_regex(path)
        assert any(m == method and pattern.match(p.replace("{}", "x")) for m, p in REAL), (
            section,
            method,
            path,
        )
    else:
        assert (method, _norm(path)) in REAL, (section, method, path)


@pytest.mark.parametrize("case", RAW["deny_examples"], ids=lambda c: f"{c['method']} {c['path']}")
def test_deny_examples_hit_real_routes_and_are_denied(case: dict[str, str]) -> None:
    regexes = [(m, template_regex(p.replace("{}", "{x}"))) for m, p in REAL]
    assert any(m == case["method"] and r.match(case["path"]) for m, r in regexes), case
    assert POLICY.match_user(case["method"], case["path"]) is None


def test_structure() -> None:
    assert set(RAW) >= {
        "version",
        "deny_code",
        "user_allow",
        "body_rules",
        "callbacks",
        "deny_examples",
    }
    assert POLICY.deny_code == "agent.capability_not_enabled"
    assert set(RAW["body_rules"]) == {"session_create", "session_patch", "events"}
    assert {r.body_rule for r in POLICY.user_allow if r.body_rule} == set(RAW["body_rules"])
    # 用户入口不得开放任何回调路径
    for kind in ("runner_binding", "host_token"):
        for route in POLICY.callbacks[kind]:
            for method in route.methods:
                sample = route.template.replace("{hook:path}", "x/y")
                sample = re.sub(r"\{[^}]+\}", "x", sample)
                if sample in ("/v1/info", "/v1/me"):
                    continue
                assert POLICY.match_user(method, sample) is None, (kind, method, sample)


def test_every_user_route_method_set_is_known() -> None:
    allowed = {"GET", "POST", "PUT", "PATCH", "DELETE", "WS"}
    for route in POLICY.user_allow:
        assert route.methods <= allowed
        assert "DELETE" not in route.methods  # 本期不开放删除
