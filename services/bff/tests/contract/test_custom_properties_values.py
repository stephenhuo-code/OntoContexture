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
