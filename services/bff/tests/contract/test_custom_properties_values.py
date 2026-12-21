from uuid import UUID

import jsonschema
import pytest
from contract_helpers import check
from custom_properties_helpers import TYPE, USER, configured, item, permissions, property_client

URL = "/bff/v1/custom-properties/me/values"


async def test_values_contract() -> None:
    client = property_client()
    assert (await client.get(URL)).status_code == 503
    body = {"name": "a.b", "revision": "v", "value": "0"}
    for value in ("0", None, "  "):
        check({**body, "value": value}, "MyPropertyEdit")
        assert (await client.patch(URL, json={**body, "value": value})).status_code == 503
    for extra in (
        {"userId": "other"},
        {"value": 0},
        {"extension": {}},
        {"editable": True},
        {"patch": []},
    ):
        with pytest.raises(jsonschema.ValidationError):
            check({**body, **extra}, "MyPropertyEdit")
        assert (await client.patch(URL, json={**body, **extra})).status_code == 422


def test_values_distinguish_zero_and_unknown() -> None:
    item = {
        "definition": {"name": "x", "fieldType": "integer", "supported": True},
        "editable": False,
    }
    for state in ("absent", "present", "unrepresentable"):
        row = {**item, "state": state}
        shown = {**row, "displayValue": "0"}
        check(shown if state == "present" else row, "MyPropertyRow")
        with pytest.raises(jsonschema.ValidationError):
            check(row if state == "present" else shown, "MyPropertyRow")


async def test_my_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    properties = [
        item(k, t)
        for k, t in [
            ("a.b", "string"),
            ("zero", "integer"),
            ("none", "integer"),
            ("huge", "integer"),
            ("other", "enum"),
            ("password", "string"),
            ("list", "table"),
        ]
    ]
    client, req, access = configured(
        monkeypatch,
        permissions("user", ViewAll="allow", EditAll="allow"),
        {"name": "user", "id": TYPE, "customProperties": properties},
        {
            "id": USER,
            "extension": {
                "a.b": "a  b",
                "zero": 0,
                "huge": 9007199254740993,
                "other": "x",
                "password": "secret",
                "list": [1],
            },
        },
    )
    resp = await client.get(URL)
    assert resp.status_code == 200
    check(resp.json(), "MyPropertyValues")
    rows = resp.json()["items"]
    assert [r.get("displayValue") for r in rows] == [
        "a  b",
        "0",
        None,
        "9007199254740993",
        "x",
        None,
        None,
    ]
    assert rows[2]["state"] == "absent" and rows[-1]["state"] == "unrepresentable"
    assert not any(r["editable"] for r in rows)
    assert "secret" not in resp.text
    assert access.await_args and access.await_args.kwargs == {"management": False}
    assert [c.args[2] for c in req.await_args_list] == [
        f"/permissions/user/{USER}",
        "/metadata/types/name/user",
        f"/users/{USER}",
    ]


@pytest.mark.parametrize("denial", ["deny", "notAllow", "conditionalAllow", "conditionalDeny"])
async def test_field_denial_precedes_view_all(monkeypatch: pytest.MonkeyPatch, denial: str) -> None:
    client, req, _ = configured(
        monkeypatch, permissions("user", ViewAll="allow", ViewCustomFields=denial)
    )
    assert (await client.get(URL)).status_code == 403
    req.assert_awaited_once()


@pytest.mark.parametrize(
    "user",
    [{"id": USER}, {"id": TYPE, "extension": {}}, {"id": USER, "deleted": True, "extension": {}}],
)
async def test_incomplete_user_is_not_empty(
    monkeypatch: pytest.MonkeyPatch, user: dict[str, object]
) -> None:
    client, _, _ = configured(
        monkeypatch,
        permissions("user", ViewCustomFields="allow"),
        {"id": TYPE, "name": "user", "customProperties": [item()]},
        user,
    )
    assert (await client.get(URL)).status_code in {403, 502}


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("n", "1e3", 422),
        ("n", "0", 503),
        ("huge", None, 403),
        ("password", "other", 403),
        ("other", None, 403),
        ("missing", "s", 404),
    ],
)
async def test_never_write(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str | None, expected: int
) -> None:
    props = [item("n", "integer"), item("huge", "integer"), item("password"), item("other", "enum")]
    client, req, _ = configured(
        monkeypatch,
        permissions("user", ViewAll="allow", EditAll="allow"),
        {"id": TYPE, "name": "user", "customProperties": props},
        {"id": USER, "extension": {"n": 0, "huge": 9007199254740993, "password": "*********"}},
    )
    resp = await client.patch(URL, json={"revision": "r", "name": name, "value": value})
    assert resp.status_code == expected
    assert all(call.args[1] == "GET" for call in req.await_args_list)


@pytest.mark.parametrize(
    "result",
    [
        "completed",
        "conflict",
        "unconfirmed",
        "denied",
        "timeout",
        "pending_approval",
        "in_progress",
        "count",
        "empty",
        "missing_id",
    ],
)
async def test_readback_contract(result: str, caplog: pytest.LogCaptureFixture) -> None:
    import json
    import logging
    from unittest.mock import AsyncMock

    from contract_helpers import ERROR

    from contexture_bff.adapters.om_client import WriteOutcome
    from contexture_bff.app.custom_properties import check_revision, confirm_result
    from contexture_core.errors import ContextureError

    caplog.set_level(logging.INFO, logger="contexture_bff")
    service = AsyncMock()
    verify = AsyncMock(return_value=result != "unconfirmed")
    if result in ("denied", "timeout"):
        verify.side_effect = ContextureError(
            "upstream.unavailable", "secretBody", status_code=403 if result == "denied" else 503
        )

    async def submit(*args: object) -> dict[str, object]:
        check_revision("old", "new" if result == "conflict" else "old")
        outcome = WriteOutcome(status="completed", message="secretBody")
        if result in ("pending_approval", "missing_id"):
            outcome.status = "pending_approval"
            if result == "pending_approval":
                outcome.changeRequestId = "pending-id"
        if result == "in_progress":
            outcome.status = "in_progress"
        if result == "count":
            outcome.pendingChangeCount = 1
        return await confirm_result(
            None if result == "empty" else {"id": USER}, outcome, verify, expected_id=UUID(USER)
        )

    service.values.side_effect = submit
    async with property_client(service=service) as client:
        response = await client.patch(
            URL, json={"revision": "old", "name": "A.b~/0", "value": None}
        )
    status = {
        "denied": 403,
        "conflict": 409,
        "timeout": 502,
        "unconfirmed": 502,
        "empty": 502,
        "missing_id": 502,
    }.get(result, 200)
    assert response.status_code == status
    if status == 200:
        check(response.json(), "WriteOutcome")
        assert response.json()["status"] == ("in_progress" if result == "count" else result)
    else:
        jsonschema.validate(response.json(), ERROR)
        if status == 502:
            assert response.json()["code"] == "properties.unconfirmed"
    service.values.assert_awaited_once()
    read = result in ("completed", "timeout", "unconfirmed", "denied")
    assert verify.await_count == int(read)
    (event,) = [json.loads(r.message) for r in caplog.records if r.name == "contexture_bff.audit"]
    (metric,) = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "contexture_bff.custom_properties"
    ]
    assert (metric["readback_ms"] is not None) == read
    assert (
        metric["outcome"]
        == event["result_summary"]["outcome"]
        == (
            response.json()["status"]
            if status == 200
            else {403: "denied", 409: "conflict", 502: "failed"}[status]
        )
    )
    assert "secretBody" not in response.text + caplog.text and "A.b~/0" not in caplog.text


@pytest.mark.parametrize(
    ("status", "code", "expected"),
    [
        (409, "om.precondition_failed", "properties.conflict"),
        (412, "om.precondition_failed", "properties.conflict"),
        (409, "upstream.rejected", "upstream.rejected"),
    ],
)
async def test_only_verified_precondition_is_stale(status: int, code: str, expected: str) -> None:
    from unittest.mock import AsyncMock

    from contexture_core.errors import ContextureError

    service = AsyncMock()
    service.values.side_effect = ContextureError(code, "privateBody", status_code=status)
    async with property_client(service=service) as client:
        response = await client.patch(
            URL, json={"name": "b.c", "revision": "privateRev", "value": None}
        )
    assert response.status_code == 409 and response.json()["code"] == expected
    assert "privateBody" not in response.text
    service.values.assert_awaited_once()


@pytest.mark.parametrize("draft", [False, True], ids=["read", "stale_edit"])
async def test_no_user_definitions_need_no_extension(
    monkeypatch: pytest.MonkeyPatch, draft: bool
) -> None:
    client, req, access = configured(
        monkeypatch,
        permissions("user", ViewAll="allow", EditAll="allow"),
        {"name": "user", "id": TYPE, "customProperties": []},
        {"id": USER},
    )
    if draft:
        response = await client.patch(URL, json={"name": "former", "revision": "v", "value": "0"})
        assert response.status_code == 404
        assert response.json()["code"] == "upstream.not_found"
    else:
        response = await client.get(URL)
        assert response.status_code == 200
        check(response.json(), "MyPropertyValues")
        assert response.json() == {"items": [], "unavailable": "editProtection"}
    assert "no-store" in response.headers["cache-control"]
    access.assert_awaited_once()
    assert [(call.args[1], call.args[2]) for call in req.await_args_list] == [
        ("GET", f"/permissions/user/{USER}"),
        ("GET", "/metadata/types/name/user"),
    ]
