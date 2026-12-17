"""042 US3 修正：编辑器列出 OM 中全部 Persona（FR-043、FR-044；OM 设置 → Personas）。"""

from om_fake import FakeOM
from shell_helpers import make_shell


def test_admin_lists_all_personas_across_pages() -> None:
    om = FakeOM()
    for i in range(105):
        om.add_persona(f"P{i:03d}", display=f"岗位{i:03d}")
    # 管理员本人不持有任何 Persona（044：平台管理员不在组织树中）
    client, _ = make_shell(om, roles=("admin",))
    resp = client.get("/bff/v1/shell/personas")
    assert resp.status_code == 200, resp.text
    personas = resp.json()["personas"]
    assert len(personas) == 105
    assert {k: personas[0][k] for k in ("fqn", "name")} == {"fqn": "P000", "name": "岗位000"}
    assert personas[0]["id"] in om.personas
    reads = [r for r in om.requests if r.url.path == "/api/v1/personas"]
    assert len(reads) >= 2
    assert all("domain" not in r.url.params for r in reads)


def test_non_admin_is_403_without_om_call() -> None:
    om = FakeOM()
    om.add_persona("QualityEngineer")
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/personas")
    assert resp.status_code == 403
    assert resp.json()["code"] == "shell.admin_required"
    assert not [r for r in om.requests if r.url.path == "/api/v1/personas"]
