"""042 US3：Persona 导航编辑器保存（FR-043–FR-045，data-model 3.4，research R2）。"""

import json
import logging
from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.adapters.om_shell import merge_navigation
from contexture_bff.audit import AUDIT_LOGGER

DEFAULT = ["home", "explore", "connections", "govern", "context-center"]
DOC_ID = "00000000-0000-0000-0000-00000000d0c1"


def item(
    i: str, hidden: bool = False, children: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    out: dict[str, Any] = {"id": i, "pageId": i, "title": i, "isHidden": hidden}
    if children is not None:
        out["children"] = children
    return out


def editor(order: list[str], more: list[str] | None = None) -> list[dict[str, Any]]:
    out = [item(i) for i in order]
    out.append(item("more", children=[item(i) for i in more or []]))
    return out


def setup(doc: dict[str, Any] | None = None) -> tuple[FakeOM, dict[str, Any]]:
    om = FakeOM()
    qe = om.add_persona("QualityEngineer")
    om.assign(qe)
    if doc is not None:
        om.documents["persona.QualityEngineer"] = {
            "id": DOC_ID,
            "name": "QualityEngineer-QualityEngineer",
            "fullyQualifiedName": "persona.QualityEngineer",
            "entityType": "page",
            "data": doc,
        }
    return om, qe


def put(client: Any, persona_id: str, items: list[dict[str, Any]]) -> Any:
    return client.put(f"/bff/v1/shell/navigation/{persona_id}", json={"items": items})


def ids(items: list[dict[str, Any]]) -> list[Any]:
    return [
        (i["id"], [c["id"] for c in i.get("children") or []]) if i["id"] == "more" else i["id"]
        for i in items
    ]


# ---------- 合并（纯函数） ----------


def test_unknown_items_keep_position_after_previous_known() -> None:
    stored = [item("om-first"), item("home"), item("om-a"), item("explore"), item("om-b")]
    merged = merge_navigation(stored, editor(["explore", "home"]))
    # om-first 原在首位 → 置首；om-a 在 home 之后；om-b 在 explore 之后
    assert ids(merged) == ["om-first", "explore", "om-b", "home", "om-a", ("more", [])]


def test_unknown_items_inside_more_kept_in_more() -> None:
    stored = [item("home"), item("more", children=[item("govern"), item("om-x")])]
    merged = merge_navigation(stored, editor(["home"], more=["context-center", "govern"]))
    assert ids(merged)[-1] == ("more", ["context-center", "govern", "om-x"])


def test_without_stored_document_editor_output_as_is() -> None:
    out = editor(DEFAULT)
    assert merge_navigation(None, out) == out


# ---------- 保存接口 ----------


def test_existing_document_patches_only_sidebar() -> None:
    om, qe = setup({"askCollateSidebar": [item("home"), item("om-only")], "other": {"k": 1}})
    client, _ = make_shell(om, roles=("admin",))
    resp = put(client, qe["id"], editor(["explore", "home"]))
    assert resp.status_code == 200, resp.text
    [patch] = [r for r in om.requests if r.method == "PATCH" and "/docStore/" in r.url.path]
    assert patch.url.path.endswith(f"/docStore/{DOC_ID}")
    ops = json.loads(patch.content)
    assert [op["path"] for op in ops] == ["/data/askCollateSidebar"]
    doc = om.documents["persona.QualityEngineer"]
    assert doc["data"]["other"] == {"k": 1}
    assert ids(doc["data"]["askCollateSidebar"])[:3] == ["explore", "home", "om-only"]


def test_missing_document_is_created() -> None:
    om, qe = setup()
    client, _ = make_shell(om, roles=("admin",))
    resp = put(client, qe["id"], editor(DEFAULT))
    assert resp.status_code == 200, resp.text
    [post] = [r for r in om.requests if r.method == "POST" and r.url.path.endswith("/docStore")]
    body = json.loads(post.content)
    assert body["name"] == "QualityEngineer-QualityEngineer"
    assert body["fullyQualifiedName"] == "persona.QualityEngineer"
    assert body["entityType"] == "page"
    assert body["data"]["askCollateSidebar"] == editor(DEFAULT)


def test_response_has_outcome_and_new_navigation() -> None:
    om, qe = setup()
    client, _ = make_shell(om, roles=("admin",))
    body = put(client, qe["id"], editor(["explore", "home"], more=["govern"])).json()
    assert body["outcome"] == {"status": "completed"}
    nav = body["navigation"]
    assert nav["source"] == "persona"
    assert [n.get("id") for n in nav["items"]][:2] == ["explore", "home"]
    assert {"type": "more", "children": ["govern"]} in nav["items"]


def test_pending_approval_outcome() -> None:
    om, qe = setup({"askCollateSidebar": [item("home")]})
    om.pending_change = "11111111-2222-3333-4444-555555555555"
    client, _ = make_shell(om, roles=("admin",))
    body = put(client, qe["id"], editor(DEFAULT)).json()
    assert body["outcome"]["status"] == "pending_approval"
    assert body["outcome"]["changeRequestId"] == om.pending_change


@pytest.mark.parametrize(
    "items",
    [
        # 所有已知模块都被隐藏，只剩未知项
        [*[item(i, hidden=True) for i in DEFAULT], item("om-only")],
        # 模块全在被隐藏的“更多”内
        [item("more", hidden=True, children=[item(i) for i in DEFAULT])],
        # 空“更多”不计为可见
        [*[item(i, hidden=True) for i in DEFAULT], item("more", children=[])],
    ],
)
def test_all_hidden_is_422(items: list[dict[str, Any]]) -> None:
    om, qe = setup()
    client, _ = make_shell(om, roles=("admin",))
    resp = put(client, qe["id"], items)
    assert resp.status_code == 422
    assert resp.json()["code"] == "shell.navigation_all_hidden"
    assert not [r for r in om.requests if "/docStore" in r.url.path and r.method != "GET"]


def test_visible_inside_more_counts() -> None:
    om, qe = setup()
    client, _ = make_shell(om, roles=("admin",))
    items = [*[item(i, hidden=True) for i in DEFAULT[1:]], item("more", children=[item("home")])]
    assert put(client, qe["id"], items).status_code == 200


def test_limits() -> None:
    om, qe = setup()
    client, _ = make_shell(om, roles=("admin",))
    assert put(client, qe["id"], [item(f"x{i}") for i in range(51)]).status_code == 422
    assert put(client, qe["id"], [item("x" * 101), *editor(DEFAULT)]).status_code == 422


def test_non_admin_is_403_without_write() -> None:
    om, qe = setup()
    client, _ = make_shell(om)
    resp = put(client, qe["id"], editor(DEFAULT))
    assert resp.status_code == 403
    assert resp.json()["code"] == "shell.admin_required"
    assert not [r for r in om.requests if "/docStore" in r.url.path]


def test_om_rejection_is_403_with_om_message() -> None:
    om, qe = setup({"askCollateSidebar": [item("home")]})
    om.fail_doc_write = 403
    client, _ = make_shell(om, roles=("admin",))
    resp = put(client, qe["id"], editor(DEFAULT))
    assert resp.status_code == 403
    assert resp.json()["code"] == "auth.om_forbidden"
    assert "doc write denied" in resp.json()["message"]


def test_save_is_audited(caplog: pytest.LogCaptureFixture) -> None:
    om, qe = setup({"askCollateSidebar": [item("home")]})
    client, _ = make_shell(om, roles=("admin",))
    with caplog.at_level(logging.INFO):
        put(client, qe["id"], editor(DEFAULT))
    audits = [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert [a["resource"]["ref"] for a in audits] == [f"PATCH openmetadata:/docStore/{DOC_ID}"]
    events = [
        json.loads(r.getMessage()) for r in caplog.records if r.name == "contexture_bff.shell"
    ]
    [event] = [e for e in events if e["operation"] == "shell.navigation.save"]
    assert event["target"] == qe["id"]
    assert event["outcome"] == "completed"


@pytest.mark.parametrize("method", ["GET", "PUT"])
@pytest.mark.parametrize("fqn", [None, "", "  \t "])
def test_navigation_requires_real_persona_fqn(method: str, fqn: str | None) -> None:
    om, qe = setup()
    if fqn is None:
        del qe["fullyQualifiedName"]
    else:
        qe["fullyQualifiedName"] = fqn
    client, _ = make_shell(om, roles=("admin",))
    response = (
        client.get(f"/bff/v1/shell/navigation/{qe['id']}")
        if method == "GET"
        else put(client, qe["id"], editor(DEFAULT))
    )
    assert response.status_code == 502
    assert om.calls == [("GET", f"/personas/{qe['id']}")]
    assert not om.documents


@pytest.mark.parametrize("method", ["GET", "PUT"])
def test_wrong_navigation_document_type_is_not_a_page(method: str) -> None:
    om, qe = setup({"askCollateSidebar": [item("home")]})
    om.documents["persona.QualityEngineer"]["entityType"] = "table"
    client, _ = make_shell(om, roles=("admin",))
    if method == "GET":
        response = client.get(f"/bff/v1/shell/navigation/{qe['id']}")
        assert response.json()["source"] == "fallback_error"
        assert not response.json().get("raw")
    else:
        response = put(client, qe["id"], editor(DEFAULT))
        assert response.status_code == 502
    assert not any(r.method in {"POST", "PATCH"} for r in om.requests)
