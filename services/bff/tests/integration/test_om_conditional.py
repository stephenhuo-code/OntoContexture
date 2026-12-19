"""T009：隔离设施中的真实 OmClient 条件写；不改变任何生产准入。"""

import asyncio
from uuid import uuid4

import pytest
from settings_lab import Lab, Window, assert_change, assert_race, authorize, baseline, snapshot

from contexture_bff.adapters.om_client import EntityTag
from contexture_bff.adapters.om_settings import permitted
from contexture_core.errors import ContextureError

pytestmark = pytest.mark.cluster


async def submit(lab: Lab, tag: EntityTag, text: str) -> str:
    assert tag.entity_id == lab.user
    allowed = await permitted(lab.om, lab.ctx, "user", {"EditDescription", "EditAll"}, lab.user)
    assert allowed is True
    try:
        _, outcome = await lab.om.request_write_if_match(
            lab.ctx,
            "PATCH",
            f"/users/{lab.user}",
            etag=tag,
            patch=[{"op": "replace", "path": "/description", "value": text}],
            persona=False,
            domain_rule="none",
        )
    except ContextureError as exc:
        if exc.code == "om.precondition_failed" and exc.status_code == 409:
            return "conflict"
        raise
    return outcome.status


@pytest.mark.parametrize("case", ["precheck", "race", "rollback", "approval"])
async def test_user_transaction(settings045: Window, case: str) -> None:
    async with settings045.open("conditional-" + case) as lab:
        await authorize(lab)
        before = await snapshot(lab)
        assert before.bio
        a, b = await baseline(lab), await baseline(lab)
        assert a.version == b.version == before.version
        one, two = uuid4().hex, uuid4().hex
        if case == "rollback":
            await lab.stage("fail-after-update-before-commit")
            with pytest.raises(ContextureError) as failure:
                await submit(lab, a, one)
            assert failure.value.status_code >= 500
            [event] = await lab.mutations()
            assert event.trace and event.stage == "rolled_back_after_update"
            assert event.version == a.version and event.matched == 1
            assert await snapshot(lab) == before
            return
        if case == "race":
            await lab.stage("barrier-after-both-prechecks")
            results = await asyncio.gather(submit(lab, a, one), submit(lab, b, two))
            assert sorted(results) == ["completed", "conflict"]
            assert_race(await lab.mutations(), before.version)
            winner = (one, two)[results.index("completed")]
        else:
            if case == "approval":
                await lab.stage("queue-first-only")
                assert await submit(lab, a, one) == "pending_approval"
                assert await snapshot(lab) == before
            assert await submit(lab, b, two) == "completed"
            winner = two
            committed = await snapshot(lab)
            if case == "precheck":
                assert await submit(lab, a, one) == "conflict"
            else:
                await lab.stage("approve-first-and-await-terminal-result")
            assert await snapshot(lab) == committed
            first, last = await lab.mutations()
            assert first.trace and last.trace and first.trace != last.trace
            assert first.version == last.version == before.version
            assert first.stage == "committed" and first.matched == 1
            assert last.matched == 0
            if case == "precheck":
                assert last.stage == "precheck"
            else:
                assert_race([first, last], before.version)
        after = await snapshot(lab)
        assert_change(before, after, winner)
        assert (await baseline(lab)).version == after.version
