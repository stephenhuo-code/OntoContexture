"""仅验证断言的拒绝分支，不能代替真实依赖测试。"""

from dataclasses import replace

import pytest
from settings_lab import Mutation, Snapshot, assert_change, assert_race

BASE = Snapshot(1.0, "initial", {"k": "v"}, {"teams": ["a"]}, {"other": 1}, ["1"], ())
NEW = replace(BASE, version=1.1, bio="draft", history=["1", "2"])
WINNER = Mutation("one", 1.0, 1, "committed")
LOSER = Mutation("two", 1.0, 0, "zero_rows")


@pytest.mark.parametrize("field", ["version", "other", "stable", "history", "extension", "bio"])
def test_rejects_false_success(field: str) -> None:
    assert_change(BASE, NEW, "draft")
    with pytest.raises(AssertionError):
        assert_change(
            BASE,
            replace(
                NEW,
                **{field: getattr(BASE, field) if field in {"version", "bio", "history"} else {}},
            ),
            "draft",
        )


@pytest.mark.parametrize(
    "bad",
    [
        replace(LOSER, stage="precheck"),
        replace(LOSER, matched=1),
        replace(LOSER, version=1.1),
        replace(LOSER, trace=WINNER.trace),
        replace(LOSER, trace=""),
        replace(LOSER, matched=False),
    ],
)
def test_rejects_unproven_race(bad: Mutation) -> None:
    assert_race([WINNER, LOSER], 1.0)
    assert_race([replace(LOSER, stage="locked_reject"), WINNER], 1.0)
    with pytest.raises(AssertionError):
        assert_race([WINNER, bad], 1.0)
    with pytest.raises(AssertionError):
        assert_race([WINNER, LOSER, bad], 1.0)
