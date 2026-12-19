"""V6. Operator provisions two isolated existing docStore documents per case."""

from dataclasses import dataclass
from urllib.parse import quote

import httpx
import pytest
from persona_probe import Body, read

pytestmark = pytest.mark.cluster


@dataclass(frozen=True)
class NavigationLab:
    admin: httpx.Client
    observer: httpx.Client
    target: str
    control: str


def document(lab: NavigationLab, key: str) -> Body:
    persona = read(lab.observer, "personas/" + key)
    assert persona["id"] == key and persona["fullyQualifiedName"]
    fqn = quote(persona["fullyQualifiedName"], safe=".")
    return read(lab.observer, "docStore/name/persona." + fqn)


def reordered(raw: list[Body]) -> tuple[list[Body], list[Body]]:
    # Independent oracle. Unknown nodes belong after the preceding known node.
    lead, home, after_home, explore, after_explore, more = raw
    assert [home["id"], explore["id"], more["id"]] == ["home", "explore", "more"]
    assert not home["isHidden"] and not explore["isHidden"]
    assert all(x["id"].startswith("t046-") for x in [lead, after_home, after_explore])
    assert len({x["id"] for x in raw}) == len(raw)
    known, extra = more["children"]
    assert known["id"] == "govern" and extra["id"].startswith("t046-")
    return [explore, home, {**more, "children": [known]}], [
        lead,
        explore,
        after_explore,
        home,
        after_home,
        more,
    ]


@pytest.mark.parametrize("status", ["completed", "pending_approval", "in_progress", "denied"])
def test_document_roundtrip(persona_navigation_lab: NavigationLab, status: str) -> None:
    lab = persona_navigation_lab
    assert lab.target != lab.control
    before, control = document(lab, lab.target), document(lab, lab.control)
    assert before["id"] != control["id"]
    data = before["data"]
    assert len(data) > 1
    raw = data["askCollateSidebar"]
    edits, expected = reordered(raw)
    path = "/bff/v1/shell/navigation/" + lab.target
    assert read(lab.admin, path)["raw"] == raw
    reply = lab.admin.put(path, json={"items": edits}, follow_redirects=False)
    current = read(lab.admin, path)
    after = document(lab, lab.target)
    assert document(lab, lab.control)["data"] == control["data"]
    assert after["id"] == before["id"]
    actual = expected if status == "completed" else raw
    assert after["data"] == {**data, "askCollateSidebar": actual}
    assert current["raw"] == actual
    if status == "denied":
        assert reply.status_code == 403
    else:
        assert reply.status_code == 200
        assert reply.json()["outcome"]["status"] == status
        assert reply.json()["navigation"] == {k: v for k, v in current.items() if k != "raw"}
