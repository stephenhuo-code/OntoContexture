"""031 C2（FR-018）：OM 2.1 的 ConnectionSecretsGuard——非管理员、非 bot 调用者改了连接目标
（hostPort、用户名、库等非豁免字段）却传掩码密码时，OM 返回 400；BFF 映射为 source.secret_required。
依据：ConnectionSecretsGuard.java（2.1.1-release）。"""

from typing import Any

import pytest
from bff_fakes import user_context
from om_fake import MASK, SECRETS_REQUIRED, FakeOM
from sources_helpers import service, upsert

from contexture_core.errors import ContextureError


def _conn(**overrides: Any) -> dict[str, Any]:
    return {**upsert()["connection"], "password": MASK, **overrides}


async def _created(om: FakeOM) -> None:
    await service(om).create_source(user_context(), upsert())


async def test_retarget_with_masked_password_is_secret_required() -> None:
    om = FakeOM()
    await _created(om)
    with pytest.raises(ContextureError) as exc:
        await service(om).update_source(
            user_context(), "mock-mes", upsert(connection=_conn(hostPort="other:3306"))
        )
    assert exc.value.code == "source.secret_required"
    assert exc.value.status_code == 400
    assert exc.value.message == "连接信息已变化，请重新输入密码"
    assert SECRETS_REQUIRED not in exc.value.message


async def test_retarget_with_new_password_saves() -> None:
    om = FakeOM()
    await _created(om)
    await service(om).update_source(
        user_context(),
        "mock-mes",
        upsert(connection=_conn(hostPort="other:3306", password="new-pw")),
    )
    assert om.secrets["mock-mes"] == "new-pw"


async def test_same_target_with_masked_password_keeps_old_behavior() -> None:
    om = FakeOM()
    await _created(om)
    await service(om).update_source(
        user_context(), "mock-mes", upsert(displayName="改名", connection=_conn())
    )
    assert om.secrets["mock-mes"] == "secret-pw"


async def test_admin_caller_is_not_guarded_by_om() -> None:
    om = FakeOM()
    om.caller_admin = True
    await _created(om)
    await service(om).update_source(
        user_context(), "mock-mes", upsert(connection=_conn(username="other"))
    )
    assert om.secrets["mock-mes"] == "secret-pw"


async def test_test_connection_against_new_target_with_masked_password() -> None:
    om = FakeOM()
    await _created(om)
    req = {"serviceName": "mock-mes", "serviceType": "Mysql", "connection": _conn(database="x")}
    with pytest.raises(ContextureError) as exc:
        await service(om).start_test_connection(user_context(), req)
    assert exc.value.code == "source.secret_required"


async def test_other_om_400_is_not_mapped() -> None:
    om = FakeOM()
    await _created(om)
    om.reject_service_put = "some other validation error"
    with pytest.raises(ContextureError) as exc:
        await service(om).update_source(user_context(), "mock-mes", upsert(connection=_conn()))
    assert exc.value.code == "upstream.rejected"
