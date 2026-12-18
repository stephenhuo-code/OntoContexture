from typing import Any

import pytest
from my_data_samples import ME, TABLE, hit, response

from contexture_bff.adapters.om_my_data import Scope, direct_follow, index_follow


@pytest.mark.parametrize(
    "invalid",
    [
        {"id": ME, "deleted": True},
        {"id": ME, "type": "team"},
        {"id": ME, "type": None},
        {"id": "invalid"},
        None,
    ],
)
def test_uncertain_follower_must_not_authorize(invalid: Any) -> None:
    scope = Scope(ME, (), frozenset({TABLE}), None)
    assert direct_follow({"id": TABLE, "followers": [invalid]}, scope) is None


@pytest.mark.parametrize("known", [True, False])
def test_direct_and_index_are_independent(known: bool) -> None:
    scope = Scope(ME, (), frozenset({TABLE} if known else set()), None)
    entity = {"id": TABLE, "followers": [{"id": ME, "type": "user"}] if known else []}
    assert direct_follow(entity, scope) is known
    assert direct_follow(entity, Scope(ME, (), None, None)) is None
    assert (
        index_follow(response(hit(1, followers=[] if known else [ME])), TABLE, scope) is not known
    )
    assert index_follow(response(hit(1)), TABLE, scope) is None
