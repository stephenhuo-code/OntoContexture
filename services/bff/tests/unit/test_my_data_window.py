"""仅检查预约脚本的分页、身份和门禁，禁止加载真实窗口。"""

import json
from typing import Any

import httpx
import pytest
from my_data_samples import ME, TABLE


def test_refuse_unapproved_origin_and_scope() -> None:
    from my_data_window import checked_origin, validate_actor

    for origin in (
        "http://example.invalid",
        "https://example.invalid/x",
        "https://u@example.invalid",
    ):
        with pytest.raises(ValueError):
            checked_origin(origin)
    assert checked_origin("https://example.invalid") == "https://example.invalid"
    session = {"user": {"tenant_id": "t", "user_id": ME, "roles": ["admin"]}, "currentDomain": None}
    actor = {"tenant": "t", "subject": ME, "role": "admin", "domain": None}
    validate_actor(session, actor)
    for key, value in (
        ("tenant", "u"),
        ("subject", TABLE),
        ("role", "ai-engineer"),
        ("domain", "D"),
    ):
        with pytest.raises(AssertionError):
            validate_actor(session, actor | {key: value})


@pytest.mark.parametrize("error", ["", "duplicate", "interrupt", "prefix", "overflow"])
def test_window_collector_never_certifies_bad_page(error: str) -> None:
    from my_data_window import pages

    calls: list[dict[str, Any]] = []

    def handle(req: httpx.Request) -> httpx.Response:
        assert req.method == "POST" and req.url.path == "/bff/v1/my-data/search"
        query = json.loads(req.content)
        calls.append(query)
        more = query["page"] == 1
        ids = range(25) if more else [0 if error == "duplicate" else 25]
        data: dict[str, Any] = {
            "items": [{"asset": {"id": str(i), "entityType": "table"}} for i in ids],
            "pageState": "next" if more else "end",
            "issues": [],
            "more": more,
            "overflow": error == "overflow",
        }
        if more and error != "prefix":
            data["prefix"] = "b" * 64
        if error == "interrupt":
            data["pageState"] = "interrupted"
        return httpx.Response(200, json=data, headers={"cache-control": "private, no-store"})

    with httpx.Client(
        base_url="https://example.invalid/bff/v1/", transport=httpx.MockTransport(handle)
    ) as c:
        if error:
            with pytest.raises(AssertionError):
                list(pages(c, {"tab": "owned"}))
        else:
            assert len(list(pages(c, {"tab": "owned"}))) == 26
            assert calls == [
                {"page": 1, "tab": "owned"},
                {"page": 2, "tab": "owned", "priorPrefix": "b" * 64},
            ]
