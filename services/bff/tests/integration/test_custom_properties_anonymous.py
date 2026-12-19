"""预约后独立验证 BFF 匿名边界。每个路径使用独立无凭据客户端。"""

import os

import httpx
import pytest
from custom_properties_gate import ANONYMOUS_READS, anonymous_origin, verify_anonymous

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize("path", ANONYMOUS_READS)
async def test_anonymous_read(path: str) -> None:
    if os.getenv("CTX_E2E_045") != "1" or os.getenv("CTX_E2E_049_READ") != "1":
        pytest.fail("未分配 045/049 只读窗口", pytrace=False)
    origin = anonymous_origin(os.getenv("CTX_E2E_BASE_URL", ""))
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=15) as client:
        await verify_anonymous(client, path)
