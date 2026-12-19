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


async def test_unproven_or_exceeded_terms_limit_interrupts_only_table_queries() -> None:
    from dataclasses import replace

    from bff_fakes import user_context
    from my_data_samples import OTHER, TrustedRead

    from contexture_bff.app.my_data import MyData, Search

    gate = TrustedRead()
    gate.scope = Scope(ME, (), frozenset({TABLE, OTHER}), None)
    reader = MyData(gate, user_context(), gate.scope)
    table = Search(tab="following", type="table", page=1)
    for kind in ["table", None]:
        result = await reader.search(table.model_copy(update={"type": kind}))
        assert result["pageState"] == "interrupted" and not gate.params
    gate.evidence = replace(gate.evidence, follow_filter_limit=1)
    assert (await reader.search(table))["stopReason"] == "syncing"
    assert not gate.params
    gate.row = hit(2, "dashboard", followers=[ME], owners=[])
    result = await reader.search(Search(tab="following", type="dashboard", page=1))
    assert result["items"][0]["follow"] == "following"
    gate.evidence = replace(gate.evidence, follow_filter_limit=2)
    gate.row = hit(1, followers=[], owners=[])
    assert (await reader.search(table))["items"][0]["follow"] == "following"
    assert all(key in gate.params[-1]["query_filter"] for key in [TABLE, OTHER])


async def test_wrong_entity_type_cannot_authorize_follow_read() -> None:
    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.app.my_data import MyData
    from contexture_core.errors import ContextureError

    gate = TrustedRead()
    gate.entity["entityType"] = "database"
    with pytest.raises(ContextureError) as failure:
        await MyData(gate, user_context(), gate.scope).relation(TABLE)
    assert failure.value.status_code == 404 and len(gate.params) == 1


async def test_index_failure_cannot_erase_verified_relation_or_mask_denial() -> None:
    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.app.my_data import MyData
    from contexture_core.auth import RequestContext
    from contexture_core.errors import ContextureError

    class IndexFailed(TrustedRead):
        status = 504

        async def read(
            self, ctx: RequestContext, path: str, params: dict[str, Any]
        ) -> dict[str, Any]:
            if path == "/search/query":
                assert TABLE in params["query_filter"] and "followers" not in params["query_filter"]
                raise ContextureError("index.failed", "不可用", status_code=self.status)
            return await super().read(ctx, path, params)

    gate = IndexFailed()
    reader = MyData(gate, user_context(), gate.scope)
    assert await reader.relation(TABLE) == {"following": False, "indexStatus": "unknown"}
    gate.status = 403
    with pytest.raises(ContextureError) as exc:
        await reader.relation(TABLE)
    assert exc.value.status_code == 403


@pytest.mark.parametrize("following", [True, False])
async def test_raw_index_cannot_confirm_duplicate_or_substituted_rows(following: bool) -> None:
    from bff_fakes import user_context
    from my_data_samples import OTHER, TrustedRead

    from contexture_bff.app.my_data import MyData

    gate = TrustedRead()
    gate.entity["followers"] = [{"id": ME}] if following else []
    gate.scope = Scope(ME, (), frozenset({TABLE} if following else set()), None)
    gate.row = hit(1, followers=[ME, ME] if following else [OTHER, OTHER])
    reader = MyData(gate, user_context(), gate.scope)
    expected = {"following": following, "indexStatus": "unknown"}
    assert await reader.relation(TABLE) == expected
    gate.row = hit(2, followers=[ME] if following else [])
    assert await reader.relation(TABLE) == expected
    assert len(gate.params) == 4
    for query in gate.params[1::2]:
        assert TABLE in query["query_filter"] and "followers" not in query["query_filter"]
        assert ME not in query["query_filter"] and "terms" not in query["query_filter"]


async def test_unproven_ownership_and_absent_relationship_cannot_probe_table() -> None:
    from dataclasses import replace

    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.app.my_data import MyData
    from contexture_core.errors import ContextureError

    gate = TrustedRead()
    gate.evidence = replace(gate.evidence, ownership=frozenset())
    for tables in (None, frozenset()):
        scope = Scope(ME, (), tables, None)
        with pytest.raises(ContextureError) as error:
            await MyData(gate, user_context(), scope).relation(TABLE)
        assert error.value.status_code == 404 and not gate.params


async def test_direct_evidence_conflict_blocks_index_and_never_implies_absence() -> None:
    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.app.my_data import MyData
    from contexture_core.errors import ContextureError

    gate = TrustedRead()
    gate.scope = Scope(ME, (), frozenset({TABLE}), None)
    reader = MyData(gate, user_context(), gate.scope)
    for followers in ([], None, [{"id": ME}, {"id": ME}]):
        gate.entity["followers"] = followers
        gate.params.clear()
        assert await reader.relation(TABLE) == {"following": None, "indexStatus": "unknown"}
        assert gate.params == [{"fields": "followers,owners,domains"}]
    gate.entity["owners"] = []
    with pytest.raises(ContextureError) as failure:
        await reader.relation(TABLE)
    assert failure.value.status_code == 404
