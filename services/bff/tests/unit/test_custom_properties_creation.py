from unittest.mock import AsyncMock

import pytest
from bff_fakes import user_context
from custom_properties_helpers import item

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.app.custom_properties import CustomProperties, Target
from contexture_core.errors import ContextureError


async def test_complete_key_and_independent_display() -> None:
    om = AsyncMock(spec=OmClient)
    personal = AsyncMock()
    service = CustomProperties(om, personal)
    ctx = user_context()
    om.request.side_effect = [[{**item(), "displayName": name}] for name in ("A", "B", "C", "B")]
    cases: list[tuple[Target, str]] = [
        ("glossary", "A"),
        ("glossaryTerm", "B"),
        ("glossary", "C"),
        ("glossaryTerm", "B"),
    ]
    for target, label in cases:
        result = await service.creation(ctx, target)
        assert result["items"][0]["name"] == "a.b"
        assert result["items"][0]["displayName"] == label
        assert (
            om.request.await_args
            and om.request.await_args.args[2] == f"/metadata/types/name/{target}/customProperties"
        )
    personal.assert_not_called()


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        [item(), item()],
        [{"name": "x"}],
        [{"name": "x", "propertyType": {"type": "type", "name": "string", "deleted": True}}],
    ],
)
async def test_bad_definition(value: object) -> None:
    om = AsyncMock(spec=OmClient)
    om.request.return_value = value
    with pytest.raises(ContextureError) as error:
        await CustomProperties(om, AsyncMock()).creation(user_context(), "glossaryTerm")
    assert error.value.status_code == 502
