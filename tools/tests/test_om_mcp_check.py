"""031 T014：OM MCP 可用性检查（FR-011，research R12）。"""

import json
from typing import Any

import httpx
import pytest

from tools import om_mcp_check as mcp


class FakeMCP:
    def __init__(self, accepted: set[str], status_for_others: int = 401, sse: bool = False) -> None:
        self.accepted = accepted
        self.other = status_for_others
        self.sse = sse
        self.methods: list[str] = []

    def transport(self) -> httpx.MockTransport:
        def handler(req: httpx.Request) -> httpx.Response:
            assert req.url.path == "/mcp"
            assert "application/json" in req.headers["accept"]
            token = req.headers["authorization"].removeprefix("Bearer ")
            if token not in self.accepted:
                return httpx.Response(self.other, json={"message": "nope"})
            msg = json.loads(req.content)
            self.methods.append(msg["method"])
            if "id" not in msg:
                return httpx.Response(202)
            result: dict[str, Any]
            if msg["method"] == "initialize":
                result = {"protocolVersion": "2025-06-18", "serverInfo": {"name": "om"}}
            elif msg["method"] == "tools/list":
                result = {"tools": [{"name": "search_metadata"}, {"name": "get_entity_details"}]}
            elif msg["method"] == "tools/call":
                assert msg["params"]["name"] == "search_metadata"
                text = json.dumps({"hits": [{"name": "b_orders"}]})
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            else:
                raise AssertionError(msg["method"])
            body = json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result})
            if self.sse:
                return httpx.Response(
                    200, text=f"data: {body}\n\n", headers={"content-type": "text/event-stream"}
                )
            return httpx.Response(200, text=body, headers={"content-type": "application/json"})

        return httpx.MockTransport(handler)


def check(fake: FakeMCP, token: str) -> mcp.Result:
    with httpx.Client(base_url="http://om", transport=fake.transport()) as http:
        return mcp.check(http, token)


def test_success_runs_initialize_list_and_search() -> None:
    fake = FakeMCP({"good"})
    res = check(fake, "good")
    assert res.outcome == "ok"
    assert fake.methods[0] == "initialize" and fake.methods[-1] == "tools/call"
    assert "tools/list" in fake.methods
    assert "search_metadata" in res.detail


def test_sse_framed_response_is_parsed() -> None:
    assert check(FakeMCP({"good"}, sse=True), "good").outcome == "ok"


def test_401_reports_token_rejected() -> None:
    res = check(FakeMCP(set()), "bad")
    assert res.outcome == "unauthorized" and "令牌" in res.detail


def test_404_reports_app_not_enabled() -> None:
    res = check(FakeMCP(set(), status_for_others=404), "x")
    assert res.outcome == "disabled" and "未启用" in res.detail


def test_missing_search_tool_is_error() -> None:
    fake = FakeMCP({"good"})
    orig = fake.transport()

    def handler(req: httpx.Request) -> httpx.Response:
        msg = json.loads(req.content)
        if msg.get("method") == "tools/list":
            body = {"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": []}}
            return httpx.Response(200, json=body)
        return orig.handle_request(req)

    with httpx.Client(base_url="http://om", transport=httpx.MockTransport(handler)) as http:
        res = mcp.check(http, "good")
    assert res.outcome == "error" and "search_metadata" in res.detail


def run_main(
    monkeypatch: pytest.MonkeyPatch, fake: FakeMCP, pat: str | None
) -> tuple[int, list[mcp.Result]]:
    seen: list[mcp.Result] = []
    real_check = mcp.check

    def recording(http: httpx.Client, token: str) -> mcp.Result:
        with httpx.Client(base_url="http://om", transport=fake.transport()) as h:
            r = real_check(h, token)
        seen.append(r)
        return r

    monkeypatch.setattr(mcp, "check", recording)

    def fake_exchanged(user: str) -> str:
        return "exchanged"

    monkeypatch.setattr(mcp, "exchanged_token", fake_exchanged)
    if pat:
        monkeypatch.setenv("OM_MCP_PAT", pat)
    else:
        monkeypatch.delenv("OM_MCP_PAT", raising=False)
    return mcp.main(["--om-url", "http://om"]), seen


def test_main_exchanged_token_success_skips_pat(monkeypatch: pytest.MonkeyPatch) -> None:
    code, seen = run_main(monkeypatch, FakeMCP({"exchanged"}), pat="pat")
    assert code == 0 and len(seen) == 1


def test_main_falls_back_to_pat_and_reports_both(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, seen = run_main(monkeypatch, FakeMCP({"pat-secret"}), pat="pat-secret")
    out = capsys.readouterr().out
    assert code == 0 and [r.outcome for r in seen] == ["unauthorized", "ok"]
    assert "交换令牌" in out and "个人访问令牌" in out
    assert "pat-secret" not in out


def test_main_both_fail_exits_nonzero(monkeypatch: pytest.MonkeyPatch) -> None:
    code, seen = run_main(monkeypatch, FakeMCP(set()), pat="pat")
    assert code == 1 and len(seen) == 2


def test_main_no_pat_after_rejection_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, seen = run_main(monkeypatch, FakeMCP(set()), pat=None)
    assert code == 1 and len(seen) == 1
    assert "OM_MCP_PAT" in capsys.readouterr().out
