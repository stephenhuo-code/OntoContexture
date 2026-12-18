import asyncio
from typing import Any

import pytest
from assets_helpers import om_client
from bff_fakes import user_context
from persona_fixtures import PersonaOM

from contexture_core.errors import ContextureError


def navigate(om: PersonaOM) -> list[dict[str, Any]]:
    from contexture_bff.adapters.om_personas import list_navigation_personas

    return asyncio.run(list_navigation_personas(om_client(om), user_context()))


@pytest.mark.parametrize("size", [0, 100, 101, 200, 201])
def test_exact_cursor_set(size: int) -> None:
    om = PersonaOM(size)
    rows = navigate(om)
    assert [r["id"] for r in rows] == list(om.personas)
    for r in om.requests:
        assert set(r.url.params) <= {"limit", "after"}
    if size:
        assert rows[0] == {
            "id": next(iter(om.personas)),
            "fqn": "P000",
            "name": "同名",
            "fixedName": "P000",
            "disambiguate": True,
        }
        assert rows[-1]["disambiguate"]
        assert not rows[1]["disambiguate"]


@pytest.mark.parametrize("fault", ["duplicate", "cycle", "missing", "short", "down"])
def test_incomplete_directory_must_not_be_returned(fault: str) -> None:
    om = PersonaOM(101)
    om.failure = fault
    with pytest.raises(ContextureError):
        navigate(om)
    om.failure = ""
    assert len(navigate(om)) == 101
