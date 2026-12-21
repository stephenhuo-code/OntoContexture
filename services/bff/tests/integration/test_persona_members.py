"""V4. Both clients load the complete original roster before any mutation."""

from dataclasses import replace

import pytest
from persona_probe import Lab, change, delayed, race, rollback, user, verified

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize(
    "order", ["add", "remove", "race", "merge", "approval", "user-side", "rollback"]
)
def test_membership_conflicts(persona_lab: Lab, order: str) -> None:
    lab = persona_lab
    before = lab.before()
    key = lab.targets[0]
    row = before[key]
    assert row.default and lab.add not in row.members and lab.remove in row.members
    add = change(lab.first, key, add=[user(lab.add)], remove=[])
    remove = change(lab.second, key, add=[], remove=[user(lab.remove)])
    if order == "rollback":
        rollback(lab, add)
        return
    if order == "race":
        winner = race(add, remove)
    elif order == "merge":
        # Force the repository's real version coalescing window. A successful
        # write still has to advance the effective concurrency token.
        lab.stage("enter-version-merge-window")
        verified(add())
        lab.stage("verify-version-merge-path")
        assert remove().status_code == 409
        winner = 0
    elif order == "approval":
        delayed(lab, add, remove)
        winner = 1
    elif order == "user-side":
        lab.stage("remove-via-user-and-wait")
        assert add().status_code == 409
        winner = 1
    else:
        winner = int(order == "remove")
        actions = (add, remove)
        verified(actions[winner]())
        assert actions[1 - winner]().status_code == 409
    members = row.members - {lab.remove} if winner else row.members | {lab.add}
    lab.verify(before, {key: replace(row, members=members)})


@pytest.mark.parametrize("failure", ["lost-authorization", "deleted-candidate"])
def test_candidate_rechecked_before_commit(persona_lab: Lab, failure: str) -> None:
    lab = persona_lab
    before = lab.before()
    key = lab.targets[0]
    assert lab.add not in before[key].members
    attempt = change(lab.first, key, add=[user(lab.add)], remove=[])
    lab.stage(failure)
    reply = attempt()
    assert reply.status_code in ({403} if failure == "lost-authorization" else {404, 409, 422})
    lab.verify(before, {})
