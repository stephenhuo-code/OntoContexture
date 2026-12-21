"""每次重新核权和重放已交付前缀，浏览器游标不授予访问权。"""

import base64
import hashlib
import hmac
import math
import re
from collections.abc import AsyncIterable, Callable

from contexture_core.errors import ContextureError


def finite_time(value: object) -> float | None:
    if type(value) is not int and type(value) is not float:
        return None
    try:
        return float(value) if math.isfinite(value) else None
    except OverflowError:
        return None


def deadline(start: float, budget: float | None, remaining: float | None) -> float:
    values = [v for v in map(finite_time, (budget, remaining)) if v is not None]
    if not values:
        raise ContextureError("members.not_configured", "未配置读取时限", status_code=503)
    if min(values) <= 0:
        raise ContextureError("members.timeout", "读取超时", status_code=504)
    return start + min(values)


def _changed() -> ContextureError:
    return ContextureError("members.changed", "查询范围已变化，请重新读取", status_code=409)


async def page[T](
    source: AsyncIterable[T], key: Callable[[T], str], scope: str, limit: int, after: str | None
) -> tuple[list[T], str | None]:
    digest = hashlib.sha256(f"v1:{limit}:{scope}".encode())
    seen: set[str] = set()

    def cursor() -> str:
        data = len(seen).to_bytes(8, "big") + digest.digest()
        return base64.urlsafe_b64encode(data).decode().rstrip("=")

    skip = 0
    if after is not None:
        if not re.fullmatch("[A-Za-z0-9_-]{54}", after):
            raise ContextureError("members.invalid", "分页参数无效", status_code=422)
        skip = int.from_bytes(base64.urlsafe_b64decode(after + "==")[:8], "big")
        if skip == 0:
            raise _changed()
    rows: list[T] = []
    async for row in source:
        ident = key(row)
        if ident in seen:
            continue
        if len(rows) == limit:
            return rows, cursor()
        seen.add(ident)
        raw = ident.encode()
        digest.update(len(raw).to_bytes(4, "big") + raw)
        if len(seen) <= skip:
            if len(seen) == skip and not hmac.compare_digest(cursor(), after or ""):
                raise _changed()
            continue
        rows.append(row)
    if after and not rows:
        raise _changed()
    return rows, None
