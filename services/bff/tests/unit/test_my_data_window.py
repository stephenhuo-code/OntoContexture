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


@pytest.mark.parametrize("fault", ["", "timeout", "conflict", "unknown"])
def test_isolated_change_never_repeats(fault: str) -> None:
    from my_data_window import change_once

    sent: list[str] = []

    def handle(req: httpx.Request) -> httpx.Response:
        assert not req.content and req.url.path.endswith(f"/tables/{TABLE}/follow")
        sent.append(req.method)
        if fault == "timeout":
            raise httpx.ReadTimeout("timeout")
        relation = {"following": fault != "conflict", "indexStatus": "lagging"}
        if req.method == "GET":
            return httpx.Response(
                200,
                json={"following": True, "indexStatus": "synced"},
                headers={"cache-control": "private, no-store"},
            )
        return httpx.Response(
            200,
            json={
                "relation": relation,
                "outcome": {"status": "unknown" if fault == "unknown" else "completed"},
            },
            headers={"cache-control": "private, no-store"},
        )

    with httpx.Client(
        base_url="https://example.invalid/", transport=httpx.MockTransport(handle)
    ) as c:
        if fault:
            with pytest.raises((AssertionError, httpx.ReadTimeout)):
                change_once(c, TABLE, True, 1, 0.001)
            assert sent == ["PUT"]
        else:
            assert change_once(c, TABLE, True, 1, 0.001)
            assert sent == ["PUT", "GET"]


def test_independent_manifest_predicates_and_missing_domain() -> None:
    from my_data_window import matches

    who = {"subject": "A", "om": ME, "groups": [TABLE]}
    row: dict[str, Any] = {
        "asset": {"entityType": "table"},
        "visible": ["A"],
        "deleted": False,
        "domains": ["d.child"],
        "owners": [["team", TABLE]],
        "followers": [TABLE],
    }
    assert matches(row, who, "d", "owned")
    assert not matches(row, who, "d", "following")
    assert matches(row | {"followers": [ME]}, who, "d", "following")
    for field, value in (
        ("visible", ["B"]),
        ("deleted", True),
        ("domains", ["distant"]),
        ("domains", []),
        ("owners", [["team", ME]]),
    ):
        assert not matches(row | {field: value}, who, "d", "owned")
    page = row | {"asset": {"entityType": "page"}, "domains": []}
    assert matches(page, who, "d", "owned")
    del page["domains"]
    with pytest.raises(KeyError):
        matches(page, who, "d", "owned")
    for kind in ("tableColumn", "tag", "glossaryTerm", "apiCollection"):
        assert not matches(
            row | {"asset": {"entityType": kind}, "followers": [ME]}, who, None, "following"
        )


@pytest.mark.parametrize("role", ["A", "B", "C"])
@pytest.mark.parametrize("fault", ["", "unknown", "mismatch", "redirect", "cache"])
def test_window_personal_access(role: str, fault: str) -> None:
    from my_data_window import check_access

    calls = []

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append((req.method, req.url.path))
        value = "denied" if role == "C" else "visible"
        payload = {"personal": value, "assets": value}
        if fault == "unknown":
            payload["assets"] = "unknown"
        if fault == "mismatch":
            payload["personal"] = "visible" if role == "C" else "denied"
        return httpx.Response(
            302 if fault == "redirect" else 200,
            headers={"cache-control": "public" if fault == "cache" else "no-store"},
            json=payload,
        )

    with httpx.Client(
        transport=httpx.MockTransport(handle), base_url="https://example.invalid/bff/v1/"
    ) as client:
        if fault:
            with pytest.raises(AssertionError):
                check_access(client, role)
        else:
            check_access(client, role)
    assert calls == [("GET", "/bff/v1/settings/access")]
