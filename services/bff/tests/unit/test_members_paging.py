from collections.abc import AsyncIterator

import pytest

from contexture_core.errors import ContextureError


async def stream(*values: str) -> AsyncIterator[str]:
    for value in values:
        yield value


async def test_prefix() -> None:
    from contexture_bff.app.member_paging import page

    rows, cursor = await page(stream("a", "a", "b"), str, "actor", 1, None)
    assert rows == ["a"] and cursor
    assert await page(stream("a", "a", "b"), str, "actor", 1, cursor) == (["b"], None)
    for scope, first, after, status in [
        ("other", "a", cursor, 409),
        ("actor", "b", cursor, 409),
        ("actor", "a", "!", 422),
        ("actor", "a", cursor + "x", 422),
    ]:
        with pytest.raises(ContextureError) as err:
            await page(stream(first, "b"), str, scope, 1, after)
        assert err.value.status_code == status


def test_budget() -> None:
    from contexture_bff.app.member_paging import deadline

    assert deadline(2, 10, 5) == 7
    assert deadline(2, None, 3) == 5
    assert deadline(2, 4, None) == 6
    for value, status in [(None, 503), (0, 504)]:
        with pytest.raises(ContextureError) as e:
            deadline(2, value, None)
        assert e.value.status_code == status


def test_unrepresentable_budget_cannot_extend_ingress_deadline() -> None:
    from contexture_bff.app.member_paging import deadline

    assert deadline(5, 10**500, 1) == 6
    with pytest.raises(ContextureError) as failure:
        deadline(5, 10**500, None)
    assert failure.value.code == "members.not_configured"
