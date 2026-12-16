"""042 FR-058 对 005 已有接口的 BFF 侧作用（spec FR-058 补充表，research R8a）。

本测试只覆盖 BFF 注入的部分：列表追加与已保存领域一致的 domain，
单实体读取与写操作不带，Persona 头随行。
OM 服务端按已保存领域的缩小由集群集成测试 T054 逐行核对。
"""

from collections.abc import Iterator

import pytest
from bff_fakes import user_context
from om_fake import FakeOM
from sources_helpers import service, upsert

from contexture_bff.adapters.om_client import OmScope, current_om_scope

D = "质量"
P = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def scoped() -> Iterator[None]:
    token = current_om_scope.set(OmScope(persona_id=P, domain_fqn=D))
    yield
    current_om_scope.reset(token)


async def test_005_calls_under_domain(scoped: None) -> None:
    om = FakeOM()
    svc = service(om)
    current_om_scope.set(None)
    await svc.create_source(user_context(), upsert())
    current_om_scope.set(OmScope(persona_id=P, domain_fqn=D))
    om.requests.clear()

    await svc.list_sources(user_context())
    await svc.get_source(user_context(), "mock-mes")

    seen: dict[str, set[str | None]] = {}
    for r in om.requests:
        path = r.url.path.removeprefix("/api/v1")
        key = (
            "single"
            if "/name/" in path
            else path.split("?")[0]
            if path in ("/services/databaseServices", "/services/ingestionPipelines", "/databases")
            else "other"
        )
        seen.setdefault(key, set()).add(r.url.params.get("domain"))
        assert r.headers["X-OpenMetadata-Persona"] == P
        assert r.method == "GET"

    assert seen["/services/databaseServices"] == {D}  # 连接页列表：OM 服务端同样按该领域缩小
    assert seen["/services/ingestionPipelines"] == {D}  # OM 服务端不识别 domain，无效果
    assert seen["/databases"] == {D}  # 计数：OM 服务端按父实体范围缩小
    assert seen["single"] == {None}  # 按名读取数据源：不带领域


async def test_005_writes_carry_no_domain(scoped: None) -> None:
    om = FakeOM()
    await service(om).create_source(user_context(), upsert())
    writes = [r for r in om.requests if r.method in ("PUT", "POST", "PATCH", "DELETE")]
    assert writes
    assert all("domain" not in r.url.params for r in writes)
