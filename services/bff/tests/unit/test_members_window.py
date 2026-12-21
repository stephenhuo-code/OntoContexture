"""只验证验收辅助逻辑，绝不建立现场连接。"""

import io

import httpx
import pytest
from integration.test_members_access import collect, next_event


def test_window_ignores_foreign_events(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CTX_E2E_047_AUDIT_SECONDS", "1")
    stream = io.StringIO(
        '{"trace_id":"other"}\n'
        '{"trace_id":"here","result_summary":{"caller":"other"}}\n'
        '{"trace_id":"here","result_summary":{"caller":"members"}}\n'
    )
    assert next_event(stream, "here")["result_summary"]["caller"] == "members"


@pytest.mark.parametrize("stalled", [True, False])
def test_window_cursor(stalled: bool) -> None:
    def page(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.params["limit"] == "1"
        end = request.url.params.get("after") == "cursor" and not stalled
        return httpx.Response(
            200,
            headers={"cache-control": "no-store"},
            json={"items": [{"id": 1}]} if end else {"items": [], "next": "cursor"},
        )

    with httpx.Client(base_url="https://window.invalid/", transport=httpx.MockTransport(page)) as c:
        if stalled:
            with pytest.raises(AssertionError):
                collect(c, "teams", size=1)
        else:
            assert collect(c, "teams", size=1) == [{"id": 1}]


def test_unscheduled_paths_do_not_read_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    from integration.test_members_access import ids

    monkeypatch.delenv("CTX_E2E_047", raising=False)
    monkeypatch.delenv("CTX_E2E_047_PATH_A", raising=False)
    with pytest.raises(pytest.skip.Exception):
        ids("PATH_A")
    monkeypatch.setenv("CTX_E2E_047", "1")
    with pytest.raises(KeyError):
        ids("PATH_A")


@pytest.mark.parametrize("seconds", ["nan", "inf", "0", "-1"])
def test_invalid_window_never_opens_client(monkeypatch: pytest.MonkeyPatch, seconds: str) -> None:
    from integration.test_members_access import actor

    monkeypatch.setenv("CTX_E2E_047", "1")
    monkeypatch.setenv("CTX_E2E_047_ORIGIN", "https://window.invalid")
    monkeypatch.setenv("CTX_E2E_047_CLIENT_SECONDS", seconds)
    with pytest.raises(pytest.fail.Exception), actor(""):
        raise AssertionError("client opened")
