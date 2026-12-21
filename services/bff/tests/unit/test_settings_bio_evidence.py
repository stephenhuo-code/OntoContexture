"""验证脱敏证据检查器，夹具不作为准入证据。"""

from typing import Any

import pytest


def example() -> dict[str, Any]:
    before = dict(
        version=1.0,
        bio="old",
        extension="e1",
        other_fields="u1",
        other_user="u2",
        history="h1",
        relations="r1",
        effects="s1",
    )
    saved = dict(before, version=1.1, bio="new", history="h2", effects="s2")
    changed = dict(saved, bio="old", extension="e2")
    cases: dict[str, Any] = {}
    for name in (
        "add",
        "edit",
        "clear",
        "stale",
        "stale_clear",
        "race",
        "extension",
        "rollback",
        "approval",
    ):
        start = dict(before, bio=None) if name == "add" else before
        target = None if name in ("clear", "stale_clear") else "new"
        final = (
            changed
            if name == "extension"
            else before
            if name == "rollback"
            else dict(saved, bio=target)
            if name in ("add", "edit", "clear")
            else saved
        )
        cases[name] = dict(
            before=start,
            submitted=target,
            after=final,
            readback=final,
            condition='W/"1.0"',
            result="completed",
            trace=name,
        )
    for name in ("stale", "stale_clear", "approval", "extension", "race"):
        case = cases[name]
        case.update(
            submitted=None if name == "stale_clear" else "loser",
            winner=case["after"],
            result="conflict",
            stage="precheck" if name.startswith("stale") else "zero_rows",
        )
    cases["approval"]["queued"] = before
    cases["rollback"].update(stage="after_update", result="failed")
    return dict(build="69b4f421", actor="self", target="self", cases=cases)


def test_matrix() -> None:
    from settings_bio_evidence import verify

    verify(example())


@pytest.mark.parametrize(
    ("case", "field", "bad"),
    [
        ("edit", "condition", "*"),
        ("race", "stage", "precheck"),
        ("stale_clear", "result", "completed"),
        ("approval", "queued", None),
        ("extension", "winner", {}),
        ("rollback", "stage", "precheck"),
        ("clear", "submitted", "not-empty"),
        ("add", "trace", ""),
    ],
)
def test_bad_proof(case: str, field: str, bad: Any) -> None:
    from settings_bio_evidence import verify

    data = example()
    data["cases"][case][field] = bad
    with pytest.raises(ValueError):
        verify(data)


@pytest.mark.parametrize(
    "field",
    [
        "version",
        "bio",
        "extension",
        "history",
        "other_fields",
        "other_user",
        "relations",
        "effects",
    ],
)
def test_incomplete_rollback(field: str) -> None:
    from settings_bio_evidence import verify

    data = example()
    item = data["cases"]["rollback"]
    item["after"] = {**item["before"], field: "drift"}
    item["readback"] = item["after"]
    with pytest.raises(ValueError):
        verify(data)
