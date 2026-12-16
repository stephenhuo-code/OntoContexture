"""OM 元数据清单快照：升级前后各导出一次并比对（031 FR-004、FR-006，data-model §2）。

export：分页读取各类实体，按 FQN 排序输出 JSON
（格式见 specs/031-om-upgrade-2-1-1/contracts/om-inventory.schema.json）。
compare：比对两份快照，输出缺失、重复、变化、新增四类差异；缺失、重复或未登记的变化使退出码为 1。

用法：
  python -m tools.om_inventory export --om-url http://openmetadata:8585 > before.json
  python -m tools.om_inventory compare before.json after.json
令牌：OM_TOKEN，或导入服务账号（KEYCLOAK_* 环境变量，同 tools.om_config）；不写盘、不打印。
"""

import argparse
import json
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

Attrs = Callable[[dict[str, Any]], dict[str, Any]]


def _none(_: dict[str, Any]) -> dict[str, Any]:
    return {}


def _own_tags(e: dict[str, Any]) -> list[str]:
    # OM 2.1 起表与 Schema 会带上级继承的标签（labelType=Derived），不属于本级
    return sorted(t["tagFQN"] for t in e.get("tags") or [] if t.get("labelType") != "Derived")


def _service(e: dict[str, Any]) -> dict[str, Any]:
    config = (e.get("connection") or {}).get("config") or {}
    return {"serviceType": e.get("serviceType"), "scheme": config.get("scheme")}


def _table(e: dict[str, Any]) -> dict[str, Any]:
    return {"columns": [c["name"] for c in e.get("columns") or []], "tags": _own_tags(e)}


def _term(e: dict[str, Any]) -> dict[str, Any]:
    related = sorted(
        [r.get("relationType"), (r.get("term") or {}).get("fullyQualifiedName")]
        for r in e.get("relatedTerms") or []
    )
    return {
        "entityStatus": e.get("entityStatus"),
        "extension": e.get("extension") or {},
        "relatedTerms": related,
    }


def _user(e: dict[str, Any]) -> dict[str, Any]:
    return {
        "roles": sorted(r["name"] for r in e.get("roles") or []),
        "teams": sorted(t["name"] for t in e.get("teams") or []),
    }


def _pipeline(e: dict[str, Any]) -> dict[str, Any]:
    return {
        "pipelineType": e.get("pipelineType"),
        "service": (e.get("service") or {}).get("fullyQualifiedName"),
        "schedule": (e.get("airflowConfig") or {}).get("scheduleInterval"),
    }


# 类别 → (接口路径, fields 参数, 关键属性)
LISTS: dict[str, tuple[str, str | None, Attrs]] = {
    "databaseServices": ("/api/v1/services/databaseServices", None, _service),
    "databases": ("/api/v1/databases", None, _none),
    "databaseSchemas": ("/api/v1/databaseSchemas", None, _none),
    "tables": ("/api/v1/tables", "columns,tags", _table),
    "glossaries": ("/api/v1/glossaries", None, _none),
    "glossaryTerms": ("/api/v1/glossaryTerms", "extension,relatedTerms", _term),
    "classifications": ("/api/v1/classifications", None, _none),
    "tags": ("/api/v1/tags", None, _none),
    "users": ("/api/v1/users", "roles,teams", _user),
    "teams": ("/api/v1/teams", None, _none),
    "roles": ("/api/v1/roles", None, _none),
    "policies": ("/api/v1/policies", None, _none),
    "bots": ("/api/v1/bots", None, _none),
    "domains": ("/api/v1/domains", None, _none),
    "ingestionPipelines": ("/api/v1/services/ingestionPipelines", None, _pipeline),
}
COLLECTION_NAMES = [*LISTS, "customProperties", "searchCounts"]
# 搜索计数的实体类型 → 清单类别（用于判断数量增长是否来自种子数据）
SEARCH_TYPE_COLLECTION = {
    "table": "tables",
    "databaseSchema": "databaseSchemas",
    "database": "databases",
    "databaseService": "databaseServices",
    "glossaryTerm": "glossaryTerms",
    "glossary": "glossaries",
    "tag": "tags",
    "classification": "classifications",
}
# 已登记的迁移改写（research R7）：(类别, 属性, 升级前的值, 升级后的值)
MIGRATIONS = [("databaseServices", "scheme", "oracle+cx_oracle", "oracle+oracledb")]
PAGE = 500


def _iter(http: httpx.Client, path: str, fields: str | None) -> Iterator[dict[str, Any]]:
    params: dict[str, Any] = {"limit": PAGE, "include": "non-deleted"}
    if fields:
        params["fields"] = fields
    while True:
        resp = http.get(path, params=params)
        resp.raise_for_status()
        body = resp.json()
        yield from body.get("data") or []
        after = (body.get("paging") or {}).get("after")
        if not after:
            return
        params["after"] = after


def _sorted(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda i: i["fqn"])


def export(http: httpx.Client, now: str | None = None) -> dict[str, Any]:
    version = http.get("/api/v1/system/version")
    version.raise_for_status()
    collections: dict[str, list[dict[str, Any]]] = {}
    for name, (path, fields, attrs) in LISTS.items():
        collections[name] = _sorted(
            [
                {"fqn": e.get("fullyQualifiedName") or e["name"], "attrs": attrs(e)}
                for e in _iter(http, path, fields)
            ]
        )
    term_type = http.get(
        "/api/v1/metadata/types/name/glossaryTerm", params={"fields": "customProperties"}
    )
    term_type.raise_for_status()
    collections["customProperties"] = _sorted(
        [
            {"fqn": p["name"], "attrs": {"type": (p.get("propertyType") or {}).get("name")}}
            for p in term_type.json().get("customProperties") or []
        ]
    )
    counts = http.get("/api/v1/search/entityTypeCounts", params={"q": "*", "index": "dataAsset"})
    counts.raise_for_status()
    aggs = counts.json().get("aggregations") or {}
    agg = aggs.get("sterms#entityType") or aggs.get("entityType") or {}
    collections["searchCounts"] = _sorted(
        [
            {"fqn": b["key"], "attrs": {"count": int(b["doc_count"])}}
            for b in agg.get("buckets") or []
            if int(b.get("doc_count") or 0) > 0
        ]
    )
    return {
        "om_version": str(version.json().get("version")),
        "taken_at": now or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collections": collections,
    }


@dataclass
class Report:
    missing: list[str] = field(default_factory=list[str])
    duplicated: list[str] = field(default_factory=list[str])
    changed: list[str] = field(default_factory=list[str])
    added: list[str] = field(default_factory=list[str])
    migrations: list[str] = field(default_factory=list[str])

    @property
    def ok(self) -> bool:
        return not (self.missing or self.duplicated or self.changed)


def _index(items: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    counts = Counter(i["fqn"] for i in items)
    return {i["fqn"]: i.get("attrs") or {} for i in items}, sorted(
        f for f, n in counts.items() if n > 1
    )


def _diff_attrs(
    name: str, fqn: str, old: dict[str, Any], new: dict[str, Any], report: Report
) -> None:
    for key in sorted(set(old) | set(new)):
        a, b = old.get(key), new.get(key)
        if a == b:
            continue
        if (name, key, a, b) in MIGRATIONS:
            report.migrations.append(f"{name}:{fqn} {key} {a}→{b}")
        else:
            report.changed.append(f"{name}:{fqn} {key}")


def compare(before: dict[str, Any], after: dict[str, Any]) -> Report:
    report = Report()
    added_per: Counter[str] = Counter()
    for name in COLLECTION_NAMES:
        if name == "searchCounts":
            continue
        old, _ = _index(before["collections"].get(name) or [])
        new, dups = _index(after["collections"].get(name) or [])
        report.duplicated += [f"{name}:{f}" for f in dups]
        for fqn in sorted(old):
            if fqn not in new:
                report.missing.append(f"{name}:{fqn}")
            else:
                _diff_attrs(name, fqn, old[fqn], new[fqn], report)
        extra = sorted(set(new) - set(old))
        added_per[name] = len(extra)
        report.added += [f"{name}:{f}" for f in extra]
    old_counts, _ = _index(before["collections"].get("searchCounts") or [])
    new_counts, _ = _index(after["collections"].get("searchCounts") or [])
    for etype in sorted(set(old_counts) | set(new_counts)):
        a = int((old_counts.get(etype) or {}).get("count") or 0)
        b = int((new_counts.get(etype) or {}).get("count") or 0)
        seeded = added_per[SEARCH_TYPE_COLLECTION.get(etype, "")]
        if a != b and not (a < b <= a + seeded):
            report.changed.append(f"searchCounts:{etype} count {a}→{b}")
    return report


def _print_report(report: Report, before: dict[str, Any], after: dict[str, Any]) -> None:
    a, b = before, after
    print(f"比对：{a['om_version']}（{a['taken_at']}）→ {b['om_version']}（{b['taken_at']}）")
    for title, rows in (
        ("缺失", report.missing),
        ("重复", report.duplicated),
        ("变化（未登记）", report.changed),
        ("已登记的迁移改写", report.migrations),
        ("新增（须来自 OM 种子数据）", report.added),
    ):
        print(f"{title}：{len(rows)}")
        for row in rows:
            print(f"  - {row}")
    print("结论：" + ("通过" if report.ok else "失败"))


def _token() -> str:
    token = os.environ.get("OM_TOKEN")
    if token:
        return token
    from tools.om_config import provisioner_token

    return provisioner_token()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="OM 元数据清单快照（031）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("--om-url", default=os.environ.get("CTX_OM_URL", "http://localhost:8585"))
    cmp = sub.add_parser("compare")
    cmp.add_argument("before", type=Path)
    cmp.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "export":
        with httpx.Client(base_url=args.om_url, timeout=60) as http:
            http.headers["Authorization"] = f"Bearer {_token()}"
            snap = export(http)
        json.dump(snap, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
        total = sum(len(v) for v in snap["collections"].values())
        print(f"om-inventory: OM {snap['om_version']}，{total} 条", file=sys.stderr)
        return 0
    before = json.loads(args.before.read_text(encoding="utf-8"))
    after = json.loads(args.after.read_text(encoding="utf-8"))
    report = compare(before, after)
    _print_report(report, before, after)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
