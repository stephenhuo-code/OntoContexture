import pytest
from pydantic import ValidationError


@pytest.mark.parametrize("name", ["A", "a" * 256, "1 _-.,;%#@!'(){}[]|=+?`  "])
def test_valid(name: str) -> None:
    from contexture_bff.app.custom_properties import PropertyCreate

    draft = PropertyCreate.model_validate(
        {
            "name": name,
            "fieldType": "string",
            "description": " x ",
            "revision": "r",
            "displayName": "  ",
        }
    )
    assert draft.name == name.rstrip() and draft.description == "x" and draft.display_name is None


@pytest.mark.parametrize("name", ["", "a" * 257, " a", "a/", "a~", "a\n", "中文", "_x"])
def test_invalid_name(name: str) -> None:
    from contexture_bff.app.custom_properties import PropertyCreate

    with pytest.raises(ValidationError):
        PropertyCreate.model_validate(
            {"name": name, "fieldType": "string", "description": "d", "revision": "r"}
        )


@pytest.mark.parametrize("category", ["user", "table", "glossaryTerm"])
async def test_no_rename_or_type_change_even_with_edit_all(
    monkeypatch: pytest.MonkeyPatch, category: str
) -> None:
    from custom_properties_helpers import TYPE, configured, item, permissions

    from contexture_bff.app.custom_properties import PropertyEdit

    key = "legacy.a"
    draft = PropertyEdit.model_validate({"revision": "r", "name": key, "displayName": " "})
    assert draft.model_dump(exclude_unset=True, by_alias=True) == {
        "name": key,
        "revision": "r",
        "displayName": None,
    }
    for extra in ({"newName": "new"}, {"fieldType": "integer"}, {"description": "　"}):
        with pytest.raises(ValidationError):
            PropertyEdit.model_validate({"name": key, "revision": "r", **extra})
    access = permissions("type", Create="allow", EditAll="allow")
    catalog = {
        "name": category,
        "id": TYPE,
        "customProperties": [item(key), item("historical", "enum")],
    }
    client, read, _ = configured(monkeypatch, catalog, access, catalog, access, catalog, access)
    async with client:
        path = "/bff/v1/custom-properties/definitions/" + category
        assert (
            await client.patch(path, json=draft.model_dump(exclude_unset=True, by_alias=True))
        ).status_code == 503
        create = {
            "name": "HISTORICAL ",
            "fieldType": "string",
            "description": "text",
            "revision": "r",
        }
        assert (await client.post(path, json=create)).status_code == 409
        assert (await client.post(path, json=create | {"name": "other"})).status_code == 503
        for method in ("PUT", "DELETE"):
            assert (await client.request(method, path)).status_code == 405
    assert read.await_count == 6 and all(c.args[1] == "GET" for c in read.await_args_list)
