"""V7 只读检查脱敏的同构建证据，不连接 OM，不产生准入结论。"""

import json
import math
import sys
from typing import Any

_CASES = {
    "add",
    "edit",
    "clear",
    "stale",
    "stale_clear",
    "race",
    "extension",
    "rollback",
    "approval",
}
_SNAPSHOT = {
    "version",
    "bio",
    "extension",
    "other_fields",
    "other_user",
    "history",
    "relations",
    "effects",
}


def require(ok: bool) -> None:
    if not ok:
        raise ValueError("简介验证证据不完整或不一致")


def label(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def snapshot(data: Any) -> dict[str, Any]:
    require(isinstance(data, dict) and data.keys() == _SNAPSHOT)
    v = data["version"]
    require(type(v) in (float, int) and 0 <= v < 1e7 and math.isfinite(v))
    require(data["bio"] is None or label(data["bio"]))
    require(all(label(data[k]) for k in _SNAPSHOT - {"version", "bio"}))
    return data


def verify(data: dict[str, Any]) -> None:
    require(data.get("build") == "69b4f421" and data.get("actor") == data.get("target") == "self")
    cases: dict[str, dict[str, Any]] = data["cases"]
    if cases.keys() != _CASES:
        raise ValueError("缺少独立验证场景")
    traces: set[str] = set()
    for name, case in cases.items():
        ref = case["trace"]
        require(label(ref) and ref not in traces)
        traces.add(ref)
        before = snapshot(case.get("before"))
        after = snapshot(case.get("after"))
        require(snapshot(case.get("readback")) == after)
        require(case.get("condition") == f'W/"{float(before["version"])}"')
        require((before["bio"] is None) == (name == "add"))
        target = case["submitted"]
        require(target is None if name in ("clear", "stale_clear") else label(target))
        require(target != before["bio"])
        if name == "rollback":
            require(
                case.get("stage") == "after_update"
                and case.get("result") == "failed"
                and after == before
            )
            continue
        require(after["version"] > before["version"] and after["history"] != before["history"])
        for key in ("other_fields", "other_user", "relations"):
            require(before[key] == after[key])
        if name == "extension":
            require(after["extension"] != before["extension"] and after["bio"] == before["bio"])
        else:
            require(after["extension"] == before["extension"] and after["bio"] != before["bio"])
        if name in ("add", "edit", "clear"):
            require(case.get("result") == "completed" and after["bio"] == target)
            continue
        require(case.get("result") == "conflict" and target != after["bio"])
        require(snapshot(case.get("winner")) == after)
        if name.startswith("stale"):
            require(case.get("stage") == "precheck")
        else:
            require(case.get("stage") in ("zero_rows", "locked_reject"))
        if name == "approval":
            require(snapshot(case.get("queued")) == before)


if __name__ == "__main__":
    try:
        verify(json.load(sys.stdin))
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        sys.exit("简介证据不完整或不一致，保持禁写")
    print("脱敏记录一致，仍须独立核实受信来源、授权、事务和读回，保持禁写")
