"""042 当前 Persona 判定（data-model 3.1，FR-030–036，research R4）。"""

from typing import Any

import pytest

from contexture_bff.adapters.om_shell import holdings, resolve_persona


def ref(name: str) -> dict[str, Any]:
    return {
        "id": f"00000000-0000-0000-0000-{abs(hash(name)) % 10**12:012d}",
        "name": name,
        "fullyQualifiedName": name,
        "displayName": f"{name}显示名",
        "type": "persona",
    }


QE, SQE, OTHER = ref("QE"), ref("SQE"), ref("OTHER")


def user(
    personas: tuple[dict[str, Any], ...] = (),
    inherited: tuple[dict[str, Any], ...] = (),
    default: dict[str, Any] | None = None,
) -> dict[str, Any]:
    u: dict[str, Any] = {"personas": list(personas), "inheritedPersonas": list(inherited)}
    if default is not None:
        u["defaultPersona"] = default
    return u


def test_holdings_union_dedup_direct_first() -> None:
    got = holdings(user((SQE,), (QE, SQE)))
    assert [p["id"] for p in got] == [SQE["id"], QE["id"]]
    assert got[0] == {"id": SQE["id"], "fqn": "SQE", "name": "SQE显示名"}


def test_holdings_missing_fields_are_empty() -> None:
    assert holdings({}) == []


def test_valid_default_is_used() -> None:
    r = resolve_persona(user((QE, SQE), default=SQE), system_default=False)
    assert r.current == {"state": "selected", "persona": holdings(user((SQE,)))[0]}
    assert (r.persona_id, r.persona_state) == (SQE["id"], None)


def test_system_default_counts_as_no_default() -> None:
    r = resolve_persona(user((QE, SQE), default=QE), system_default=True)
    assert r.current == {"state": "unselected", "needsChoice": True}
    assert (r.persona_id, r.persona_state) == (None, None)


def test_leftover_default_not_held_is_no_default() -> None:
    """P2：离组后残留的默认值不算持有，只视为未选择。"""
    r = resolve_persona(user((QE, SQE), default=OTHER), system_default=False)
    assert r.current == {"state": "unselected", "needsChoice": True}


def test_single_holding_used_directly() -> None:
    r = resolve_persona(user(inherited=(QE,)), system_default=False)
    assert r.current["state"] == "selected"
    assert r.persona_id == QE["id"]


def test_single_holding_with_leftover_default() -> None:
    r = resolve_persona(user((QE,), default=OTHER), system_default=False)
    assert r.persona_id == QE["id"]


def test_no_holdings_is_none() -> None:
    r = resolve_persona(user(default=OTHER), system_default=False)
    assert r.current == {"state": "none"}
    assert (r.persona_id, r.persona_state) == (None, None)


def test_session_selected_still_held_is_kept() -> None:
    r = resolve_persona(
        user((QE, SQE), default=QE),
        system_default=False,
        persona_id=SQE["id"],
        persona_state="selected",
    )
    assert r.persona_id == SQE["id"]
    assert r.persona_state == "selected"
    assert r.current["persona"]["id"] == SQE["id"]


def test_session_selected_no_longer_held_is_recomputed() -> None:
    r = resolve_persona(
        user((QE, SQE)), system_default=False, persona_id=OTHER["id"], persona_state="selected"
    )
    assert r.current == {"state": "unselected", "needsChoice": True}
    assert (r.persona_id, r.persona_state) == (None, None)


def test_session_selected_lost_falls_back_to_single() -> None:
    r = resolve_persona(
        user((QE,)), system_default=False, persona_id=SQE["id"], persona_state="selected"
    )
    assert (r.persona_id, r.persona_state) == (QE["id"], None)


def test_deferred_kept_without_prompt() -> None:
    r = resolve_persona(user((QE, SQE)), system_default=False, persona_state="deferred")
    assert r.current == {"state": "unselected", "needsChoice": False}
    assert (r.persona_id, r.persona_state) == (None, "deferred")


def test_deferred_kept_when_default_is_system_default() -> None:
    r = resolve_persona(user((QE, SQE), default=QE), system_default=True, persona_state="deferred")
    assert r.current == {"state": "unselected", "needsChoice": False}


@pytest.mark.parametrize(
    ("u", "expected"),
    [
        (user((QE, SQE), default=SQE), SQE["id"]),  # 已有有效默认值
        (user((QE,)), QE["id"]),  # 只剩一个
        (user(), None),  # 没有 Persona
    ],
)
def test_deferred_invalidated_is_recomputed(u: dict[str, Any], expected: str | None) -> None:
    r = resolve_persona(u, system_default=False, persona_state="deferred")
    assert r.persona_state is None
    assert r.persona_id == expected


def test_unknown_session_state_is_ignored() -> None:
    r = resolve_persona(
        user((QE,)), system_default=False, persona_id=SQE["id"], persona_state="bogus"
    )
    assert r.persona_id == QE["id"]
