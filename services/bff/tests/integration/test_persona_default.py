"""V5. Each case owns its entire isolated default set."""

from dataclasses import replace
from uuid import uuid4

import pytest
from persona_probe import Lab, change, default_change, delayed, race, rollback, user, verified

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize(
    "case", ["empty", "replace", "cancel", "approval", "rollback", "edit", "members"]
)
def test_default_interleaving(persona_lab: Lab, case: str) -> None:
    lab = persona_lab
    before = lab.before()
    a, b, c = lab.targets
    old = None if case == "empty" else a
    assert {k for k, v in before.items() if v.default} == ({a} if old else set())
    target = None if case == "cancel" else b
    second = default_change(lab.second, old, c)
    if case in ("edit", "members"):
        assert lab.add not in before[a].members
        stale = (
            change(lab.first, a, displayName=uuid4().hex)
            if case == "edit"
            else change(lab.first, a, add=[user(lab.add)], remove=[])
        )
        verified(second())
        assert stale().status_code == 409
        selected = c
    elif case == "rollback":
        rollback(lab, second)
        return
    else:
        first = default_change(lab.first, old, target)
        if case == "approval":
            delayed(lab, first, second)
            selected = c
        else:
            selected = (target, c)[race(first, second)]
    expected = {
        k: replace(v, default=k == selected)
        for k, v in before.items()
        if v.default != (k == selected)
    }
    lab.verify(before, expected)
