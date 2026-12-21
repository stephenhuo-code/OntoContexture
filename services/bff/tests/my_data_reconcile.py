"""只读离线对账。输入结构见 unit/test_my_data_reconcile.py，标识应先一致脱敏。"""

import json
import sys
from itertools import product
from typing import Any

from contract_helpers import SPEC

KINDS = set(SPEC["components"]["schemas"]["EntityType"]["enum"])
NO_DIRECT_FOLLOW = {"tableColumn", "tag", "glossaryTerm", "apiCollection"}
SCOPES = ("all", "parent", "child")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def compare(data: dict[str, Any], tab: str, matrix: dict[str, dict[str, str]]) -> dict[str, int]:
    expected = data["expected"]
    seen: set[str] = set()
    columns: set[str] = set()
    tables = databases = 0
    relation = "ownership" if tab == "owned" else "following"
    for kind, key in expected:
        require(kind in KINDS and isinstance(key, str) and bool(key.strip()), "清单引用无效")
        require(
            matrix[kind]["search"] == "verified" and matrix[kind][relation] == "verified",
            "清单命中与检索或关系证据矛盾",
        )
        if kind == "tableColumn":
            require(tab == "owned" and key not in columns, "列被重复计入或出现在关注")
            columns.add(key)
            continue
        require(key not in seen, "清单含重复资产")
        seen.add(key)
        tables += kind == "table"
        databases += kind == "database"
    window = expected[:10000]
    pages = data["pages"]
    require(len(pages) == max(1, (len(window) + 24) // 25), "页数错误")
    for i, page in enumerate(pages):
        state = "next" if i + 1 < len(pages) else "end"
        require(
            page.get("pageState", state) == state and not page.get("stopReason"),
            "中断页不能用于对账",
        )
        require(page["refs"] == window[i * 25 : (i + 1) * 25], "分页缺项、重复或顺序错误")
        require(page["overflow"] is (len(expected) > 10000), "窗口标记错误")
        require(page["more"] is (i + 1 < len(pages)), "翻页标记错误")
    return {"total": len(seen), "table": tables, "database": databases}


def verify(data: dict[str, Any]) -> None:
    types = data["types"]
    require(set(types) == KINDS and len(types) == 24, "类型矩阵缺项")
    for kind, record in types.items():
        if kind in NO_DIRECT_FOLLOW:
            require(record["following"] == "unsupported", "当前矩阵无独立关注依据")
        require(
            set(record) == {"search", "summary", "ownership", "following"}
            and set(record.values()) <= {"verified", "unsupported"},
            "能力尚未核实",
        )
    rows = data["rows"]
    subjects = {row["subject"] for row in rows}
    require(
        len(subjects) == 2 and all(isinstance(s, str) and s for s in subjects), "需两个独立主体"
    )
    require(
        len(rows) == 6
        and {(row["subject"], row["scope"]) for row in rows} == set(product(subjects, SCOPES)),
        "主体和领域组合不完整",
    )
    for row in rows:
        counts = compare(row["owned"], "owned", types)
        compare(row["following"], "following", types)
        snapshots = row["counts"]
        require(
            len(snapshots) >= 2
            and all(
                sample == counts and all(type(n) is int for n in sample.values())
                for sample in snapshots
            ),
            "完整拥有统计不一致或无法核实",
        )


def verify_follow(data: dict[str, Any]) -> None:
    """V5 专用夹具。两人初始均未关注同一张自有表，依次加入，再依次取消。"""
    table, before, steps = data["table"], data["before"], data["steps"]
    require(isinstance(table, str) and bool(table.strip()), "缺少表")
    require(
        isinstance(before, dict) and len(before) == 2 and all(x.strip() for x in before),
        "需两个独立主体",
    )
    require(isinstance(steps, list) and len(steps) == 4, "两人均需完成闭环")
    current = dict.fromkeys(before, False)
    first = steps[0]["subject"]
    require(first in current, "未知主体")
    second = next(x for x in current if x != first)
    for actor, step in zip((first, second, first, second), steps, strict=True):
        target = not current[actor]
        current[actor] = target
        require(step["subject"] == actor, "操作顺序错误")
        require(
            step["writes"] == [["PUT" if target else "DELETE", actor, table]], "写入目标或次数错误"
        )
        for key in ("direct", "following"):
            actual = step[key]
            require(
                actual.keys() == current.keys() and all(actual[k] is v for k, v in current.items()),
                "本人关系或列表不一致",
            )
        # 记录旧索引、核对读取失败和最终一致三个时刻，未知阶段不能解除互斥。
        for key, expected in (
            ("index", [not target, None, target]),
            ("locked", [True, True, False]),
        ):
            values = step[key]
            require(
                isinstance(values, list)
                and len(values) == 3
                and all(a is b for a, b in zip(values, expected, strict=True)),
                "收敛或互斥证据错误",
            )
        require(step["counts"] == before, "拥有统计发生变化")
        for snapshot in (before, step["counts"]):
            for counts in snapshot.values():
                require(
                    isinstance(counts, list)
                    and len(counts) == 3
                    and all(type(v) is int and v >= 0 for v in counts)
                    and counts[0] >= counts[1] + counts[2]
                    and counts[1] >= 1,
                    "缺少自有表精确统计",
                )


if __name__ == "__main__":
    try:
        require(sys.argv[1:] in ([], ["--follow"]), "未知对账模式")
        check = verify_follow if sys.argv[1:] else verify
        check(json.load(sys.stdin))
    except (TypeError, KeyError, ValueError, AttributeError):
        sys.exit("对账失败，请核对脱敏证据与独立清单")
    print("输入清单一致，仍需独立确认来源、授权、能力和边界证据")
