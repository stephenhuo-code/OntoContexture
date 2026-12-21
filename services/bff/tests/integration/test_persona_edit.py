"""V3. Requires the approved, per-test isolated persona_lab fixture."""

from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from persona_probe import ROOT, Lab, change, delayed, race, rollback, snapshot, user

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize("fail", [False, True])
def test_create_relation_is_atomic(persona_lab: Lab, fail: bool) -> None:
    lab = persona_lab
    before = lab.before()
    name = "probe-" + uuid4().hex
    body = {"name": name, "directMembers": [user(lab.add)]}

    def first() -> httpx.Response:
        return lab.first.post(ROOT, json=body, follow_redirects=False)

    if fail:
        rollback(lab, first)
        return
    race(first, lambda: lab.second.post(ROOT, json=body, follow_redirects=False))
    after = snapshot(lab.observer)
    (key,) = after.keys() - before.keys()
    created = after.pop(key)
    assert after == before
    assert created.name == name and created.members == {lab.add}
    assert not created.default and created.version > 0


@pytest.mark.parametrize("approval", [True, False])
def test_edit_current_default(persona_lab: Lab, approval: bool) -> None:
    lab = persona_lab
    before = lab.before()
    key = lab.targets[0]
    assert before[key].default
    labels = [uuid4().hex, uuid4().hex]
    first = change(lab.first, key, displayName=labels[0])
    second = change(lab.second, key, displayName=labels[1])
    if approval:
        delayed(lab, first, second)
        winner = 1
    else:
        winner = race(first, second)
    lab.verify(before, {key: replace(before[key], display=labels[winner])})


def test_existing_name_conflicts_even_without_members(persona_lab: Lab) -> None:
    lab = persona_lab
    before = lab.before()
    name = before[lab.targets[0]].name
    reply = lab.first.post(ROOT, json={"name": name}, follow_redirects=False)
    assert reply.status_code == 409
    lab.verify(before, {})
