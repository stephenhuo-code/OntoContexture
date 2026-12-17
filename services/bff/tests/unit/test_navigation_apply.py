"""042 US2：Persona 侧栏定制的应用规则（FR-041、FR-042，research R2）。"""

from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.adapters.om_shell import apply_navigation

DEFAULT = ["home", "explore", "connections", "govern", "context-center"]


def item(
    i: str, hidden: bool = False, children: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    out: dict[str, Any] = {"id": i, "pageId": i, "title": i, "isHidden": hidden}
    if children is not None:
        out["children"] = children
    return out


def ids(nodes: list[dict[str, Any]]) -> list[Any]:
    return [n["id"] if n["type"] == "module" else ("more", n["children"]) for n in nodes]


def test_saved_order_and_more_position() -> None:
    nodes = apply_navigation(
        [
            item("explore"),
            item("more", children=[item("govern"), item("context-center")]),
            item("home"),
            item("connections"),
        ]
    )
    assert ids(nodes) == ["explore", ("more", ["govern", "context-center"]), "home", "connections"]


def test_hidden_items_and_hidden_more() -> None:
    nodes = apply_navigation(
        [
            item("home"),
            item("explore", hidden=True),
            item("more", hidden=True, children=[item("govern")]),
            item("connections"),
            item("context-center"),
        ]
    )
    # 隐藏的项、隐藏的“更多”整组不显示；已出现过的模块不重复追加
    assert ids(nodes) == ["home", "connections", "context-center"]


def test_more_without_visible_children_is_dropped() -> None:
    nodes = apply_navigation([*map(item, DEFAULT), item("more", children=[item("x", True)])])
    assert ids(nodes) == DEFAULT


def test_missing_modules_appended_after_more() -> None:
    # 从未出现的模块追加在末尾（“更多”之后），与 OM applySidebarCustomization 一致
    nodes = apply_navigation([item("home"), item("more", children=[item("govern")])])
    assert ids(nodes) == ["home", ("more", ["govern"]), "explore", "connections", "context-center"]


def test_unknown_ids_ignored_and_missing_modules_appended() -> None:
    nodes = apply_navigation(
        [item("context-center"), item("om-only"), item("more", children=[item("om-x")])]
    )
    assert ids(nodes) == ["context-center", "home", "explore", "connections", "govern"]


def test_hidden_or_grouped_modules_not_reappended() -> None:
    nodes = apply_navigation(
        [item("home"), item("explore", hidden=True), item("more", children=[item("govern", True)])]
    )
    assert ids(nodes) == ["home", "connections", "context-center"]


def persona_om(doc: dict[str, Any] | None = None) -> tuple[FakeOM, dict[str, Any]]:
    om = FakeOM()
    qe = om.add_persona("QualityEngineer")
    om.assign(qe)
    if doc is not None:
        om.documents["persona.QualityEngineer"] = {
            "id": "00000000-0000-0000-0000-00000000d0c1",
            "fullyQualifiedName": "persona.QualityEngineer",
            "data": doc,
        }
    return om, qe


def test_session_reads_navigation_once_for_current_persona() -> None:
    om, _ = persona_om({"askCollateSidebar": [item("explore"), item("home")]})
    client, _ = make_shell(om)
    nav = client.get("/bff/v1/shell/session").json()["navigation"]
    assert nav["source"] == "persona"
    assert ids(nav["items"])[:2] == ["explore", "home"]
    reads = [r for r in om.requests if r.url.path.startswith("/api/v1/docStore/name/")]
    assert len(reads) == 1
    assert reads[0].url.path.endswith("/docStore/name/persona.QualityEngineer")


def test_missing_document_is_default() -> None:
    om, _ = persona_om()
    client, _ = make_shell(om)
    nav = client.get("/bff/v1/shell/session").json()["navigation"]
    assert nav == {"source": "default", "items": [{"type": "module", "id": m} for m in DEFAULT]}


@pytest.mark.parametrize("status", [403, 503])
def test_read_failure_is_fallback_error(status: int) -> None:
    om, _ = persona_om({"askCollateSidebar": [item("explore")]})
    om.fail_doc_read = status
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/session")
    assert resp.status_code == 200, resp.text
    nav = resp.json()["navigation"]
    assert nav["source"] == "fallback_error"
    assert ids(nav["items"]) == DEFAULT
    assert nav["error"]["code"] in ("auth.om_forbidden", "upstream.unavailable")


def test_no_persona_does_not_read_document() -> None:
    om = FakeOM()
    client, _ = make_shell(om)
    nav = client.get("/bff/v1/shell/session").json()["navigation"]
    assert nav["source"] == "default"
    assert not [r for r in om.requests if "/docStore" in r.url.path]


def test_navigation_endpoint_non_admin_only_current_persona() -> None:
    om, qe = persona_om({"askCollateSidebar": [item("explore")]})
    other = om.add_persona("Other")
    client, _ = make_shell(om)
    client.get("/bff/v1/shell/session")
    own = client.get(f"/bff/v1/shell/navigation/{qe['id']}")
    assert own.status_code == 200
    assert "raw" not in own.json()
    assert client.get(f"/bff/v1/shell/navigation/{other['id']}").status_code == 403


def test_navigation_endpoint_admin_gets_raw() -> None:
    raw = [item("explore"), item("om-only")]
    om, qe = persona_om({"askCollateSidebar": raw})
    client, _ = make_shell(om, roles=("admin",))
    body = client.get(f"/bff/v1/shell/navigation/{qe['id']}").json()
    assert body["source"] == "persona"
    assert body["raw"] == raw
