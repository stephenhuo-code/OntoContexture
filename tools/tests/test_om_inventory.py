"""031 T010：OM 元数据清单快照的导出与比对（FR-004、FR-006，data-model §2）。"""

import json
from pathlib import Path
from typing import Any

import httpx
import jsonschema
import pytest

from tools import om_inventory as inv

SCHEMA = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "specs/031-om-upgrade-2-1-1/contracts/om-inventory.schema.json"
    ).read_text(encoding="utf-8")
)


def _page(items: list[dict[str, Any]], after: str | None) -> dict[str, Any]:
    return {"data": items, "paging": {"after": after} if after else {}}


class FakeOM:
    """按路径返回分页数据；未登记的集合返回空列表。"""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.pages: dict[str, list[dict[str, Any]]] = {
            "/api/v1/tables": [
                _page(
                    [
                        {
                            "fullyQualifiedName": "mes.db.s.b_orders",
                            "columns": [{"name": "id"}, {"name": "qty"}],
                            "tags": [
                                {"tagFQN": "Tier.Tier1", "labelType": "Manual"},
                                {"tagFQN": "PII.Sensitive", "labelType": "Derived"},
                            ],
                        }
                    ],
                    "cursor1",
                ),
                _page(
                    [{"fullyQualifiedName": "mes.db.s.a_lots", "columns": [], "tags": []}],
                    None,
                ),
            ],
            "/api/v1/glossaryTerms": [
                _page(
                    [
                        {
                            "fullyQualifiedName": "质量.不合格品",
                            "entityStatus": "Approved",
                            "extension": {"ctx_kind": "object"},
                            "relatedTerms": [
                                {
                                    "relationType": "hasProperty",
                                    "term": {"fullyQualifiedName": "质量.缺陷类型"},
                                }
                            ],
                        }
                    ],
                    None,
                )
            ],
            "/api/v1/services/databaseServices": [
                _page([{"fullyQualifiedName": "mes", "serviceType": "Mysql"}], None)
            ],
        }

    def transport(self) -> httpx.MockTransport:
        def handler(req: httpx.Request) -> httpx.Response:
            assert req.headers["authorization"] == "Bearer tok"
            path = req.url.path
            self.calls.append(f"{path}?{req.url.query.decode()}")
            if path == "/api/v1/system/version":
                return httpx.Response(200, json={"version": "2.0.3"})
            if path == "/api/v1/metadata/types/name/glossaryTerm":
                props = [{"name": "ctx_kind", "propertyType": {"name": "enum"}}]
                return httpx.Response(200, json={"customProperties": props})
            if path == "/api/v1/search/entityTypeCounts":
                buckets = [{"key": "table", "doc_count": 2}, {"key": "topic", "doc_count": 0}]
                return httpx.Response(
                    200, json={"aggregations": {"sterms#entityType": {"buckets": buckets}}}
                )
            pages = self.pages.get(path)
            if pages is None:
                return httpx.Response(200, json=_page([], None))
            after = req.url.params.get("after")
            index = 0 if after is None else int(after.removeprefix("cursor"))
            return httpx.Response(200, json=pages[index])

        return httpx.MockTransport(handler)


def export(om: FakeOM) -> dict[str, Any]:
    with httpx.Client(base_url="http://om", transport=om.transport()) as http:
        http.headers["Authorization"] = "Bearer tok"
        return inv.export(http, now="2026-12-15T00:00:00Z")


def test_export_follows_paging_sorts_by_fqn_and_matches_schema() -> None:
    om = FakeOM()
    snap = export(om)
    jsonschema.validate(snap, SCHEMA)
    assert snap["om_version"] == "2.0.3"
    tables = snap["collections"]["tables"]
    assert [t["fqn"] for t in tables] == ["mes.db.s.a_lots", "mes.db.s.b_orders"]
    assert any("after=cursor1" in c for c in om.calls)


def test_export_keeps_only_own_table_tags_not_inherited_derived() -> None:
    snap = export(FakeOM())
    orders = next(t for t in snap["collections"]["tables"] if t["fqn"].endswith("b_orders"))
    assert orders["attrs"]["columns"] == ["id", "qty"]
    assert orders["attrs"]["tags"] == ["Tier.Tier1"]


def test_export_records_term_relations_extension_and_search_counts() -> None:
    snap = export(FakeOM())
    term = snap["collections"]["glossaryTerms"][0]
    assert term["attrs"]["extension"] == {"ctx_kind": "object"}
    assert term["attrs"]["relatedTerms"] == [["hasProperty", "质量.缺陷类型"]]
    assert snap["collections"]["searchCounts"] == [{"fqn": "table", "attrs": {"count": 2}}]
    assert snap["collections"]["customProperties"] == [
        {"fqn": "ctx_kind", "attrs": {"type": "enum"}}
    ]


def snap(**cols: list[dict[str, Any]]) -> dict[str, Any]:
    base: dict[str, Any] = {name: [] for name in inv.COLLECTION_NAMES}
    base.update(cols)
    return {"om_version": "x", "taken_at": "2026-12-15T00:00:00Z", "collections": base}


def item(fqn: str, **attrs: Any) -> dict[str, Any]:
    return {"fqn": fqn, "attrs": attrs}


def test_compare_identical_snapshots_passes() -> None:
    a = snap(tables=[item("t1", columns=["id"])], roles=[item("DataSteward")])
    report = inv.compare(a, a)
    assert report.ok
    assert report.missing == report.duplicated == report.changed == report.added == []


def test_compare_flags_missing_and_duplicated_and_fails() -> None:
    before = snap(tables=[item("t1"), item("t2")])
    after = snap(tables=[item("t1"), item("t1")])
    report = inv.compare(before, after)
    assert not report.ok
    assert report.missing == ["tables:t2"]
    assert report.duplicated == ["tables:t1"]


def test_compare_lists_added_items_as_seed_without_failing() -> None:
    before = snap(roles=[item("DataSteward")])
    after = snap(roles=[item("DataSteward"), item("OntologyEditor")])
    report = inv.compare(before, after)
    assert report.ok
    assert report.added == ["roles:OntologyEditor"]


def test_compare_changed_attrs_fail_unless_registered_migration_rewrite() -> None:
    before = snap(
        tables=[item("t1", columns=["id"])],
        databaseServices=[item("erp", serviceType="Oracle", scheme="oracle+cx_oracle")],
    )
    after = snap(
        tables=[item("t1", columns=["id", "new"])],
        databaseServices=[item("erp", serviceType="Oracle", scheme="oracle+oracledb")],
    )
    report = inv.compare(before, after)
    assert not report.ok
    assert report.changed == ["tables:t1 columns"]
    assert report.migrations == ["databaseServices:erp scheme oracle+cx_oracle→oracle+oracledb"]


def test_compare_search_count_drop_fails_but_seed_growth_is_explained() -> None:
    before = snap(searchCounts=[item("table", count=10), item("glossaryTerm", count=5)])
    after = snap(
        searchCounts=[item("table", count=9), item("glossaryTerm", count=6)],
        glossaryTerms=[item("系统.新增种子")],
    )
    report = inv.compare(before, after)
    assert not report.ok
    assert "searchCounts:table count 10→9" in report.changed
    assert all("glossaryTerm count" not in c for c in report.changed)


@pytest.mark.parametrize("argv", [["compare"], ["export", "--om-url"]])
def test_cli_rejects_incomplete_arguments(argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        inv.main(argv)


def test_cli_compare_exit_code_and_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(snap(tables=[item("t1")])), encoding="utf-8")
    b.write_text(json.dumps(snap()), encoding="utf-8")
    assert inv.main(["compare", str(a), str(b)]) == 1
    out = capsys.readouterr().out
    assert "缺失" in out and "tables:t1" in out
    assert inv.main(["compare", str(a), str(a)]) == 0
