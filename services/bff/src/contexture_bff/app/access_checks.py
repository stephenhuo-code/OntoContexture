"""同一准入请求内的独立核权。"""

import asyncio
from collections.abc import Coroutine
from typing import Any


async def check_pair[A, B](
    first: Coroutine[Any, Any, A], second: Coroutine[Any, Any, B]
) -> tuple[A, B]:
    """预期的拒绝和未知由各项处理。取消或意外失败时收回同组任务，保留原异常。"""
    left = asyncio.create_task(first)
    right = asyncio.create_task(second)
    try:
        a, b = await asyncio.gather(left, right)
        return a, b
    except BaseException:
        left.cancel()
        right.cancel()
        await asyncio.gather(left, right, return_exceptions=True)
        raise
