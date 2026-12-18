"""仅在有每条写路径的 V7 证据后才可开放简介写入。"""

from typing import Any

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_settings import permitted, read_self
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

# 生产未核实版本推进、存储条件与回滚。不可由 HTTP、环境变量或用户角色绕过。
BIO_WRITE_VERIFIED = False


def _conflict() -> ContextureError:
    return ContextureError("settings.bio_conflict", "简介已更新，请重新读取后编辑", status_code=409)


def _unknown() -> ContextureError:
    return ContextureError(
        "settings.write_unconfirmed", "尚未确认更新，请重新读取", status_code=502
    )


async def save_bio(
    om: OmClient,
    ctx: RequestContext,
    user_id: str,
    original: str | None,
    description: str,
    *,
    verified: bool = False,
) -> dict[str, Any]:
    if not verified:
        raise ContextureError(
            "om.conditional_write_unavailable", "简介写入尚未通过并发验证", status_code=503
        )
    allowed = await permitted(om, ctx, "user", {"EditDescription", "EditAll"}, user_id)
    if allowed is not True:
        raise ContextureError(
            "authz.denied", "无法确认简介编辑权限", status_code=403 if allowed is False else 503
        )
    path = f"/users/{user_id}"
    latest, tag = await om.request_versioned(ctx, path, persona=False, domain_rule="none")
    if latest.get("name") != ctx.username or latest.get("deleted") or latest.get("isBot"):
        raise ContextureError("authz.denied", "本人身份不一致", status_code=403)
    if "description" not in latest:
        raise ContextureError("settings.profile_incomplete", "无法确认简介原文", status_code=503)
    if latest["description"] != original:
        raise _conflict()
    if (original or "") == description:
        raise ContextureError("settings.invalid_input", "简介没有变化", status_code=422)
    try:
        _, outcome = await om.request_write_if_match(
            ctx,
            "PATCH",
            path,
            etag=tag,
            persona=False,
            domain_rule="none",
            patch=[{"op": "replace", "path": "/description", "value": description}],
        )
    except ContextureError as exc:
        if exc.code == "om.precondition_failed":
            raise _conflict() from exc
        if exc.code == "om.conditional_write_unavailable":
            raise
        if exc.status_code >= 500:
            raise _unknown() from exc
        raise ContextureError(
            "settings.bio_rejected", "更新简介被拒绝", status_code=exc.status_code
        ) from exc
    result = outcome.model_dump(exclude_none=True, exclude={"message"})
    if outcome.status != "completed":
        return {"outcome": result}
    try:
        reread = await read_self(om, ctx)
    except ContextureError as exc:
        raise _unknown() from exc
    if (
        reread.get("id") != user_id
        or "description" not in reread
        or (reread["description"] if reread["description"] is not None else "") != description
    ):
        raise _unknown()
    return {"description": reread["description"], "outcome": result}
