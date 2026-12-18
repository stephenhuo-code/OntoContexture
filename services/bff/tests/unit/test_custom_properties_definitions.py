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
