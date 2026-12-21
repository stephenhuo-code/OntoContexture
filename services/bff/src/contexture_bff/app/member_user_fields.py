"""047 用户字段白名单。OM UserResource 的 roles 属于 ViewBasic，domains 和
defaultPersona 需要 ViewAll。用户默认值可能由 UserRepository 回退到系统 Persona。
"""

import re

from contexture_bff.adapters.om_members import Directory, Row, entity_id, invalid, rows
from contexture_bff.adapters.om_users import EMAIL_DOMAIN


def attributes(user: Row) -> Row:
    result: Row = {}
    if isinstance(user.get("isAdmin"), bool):
        result["isAdmin"] = user["isAdmin"]
    # 与 045 个人资料一致，仅投影已验证的非 044 技术地址。
    email = user.get("email")
    if (
        user.get("isEmailVerified") is True
        and isinstance(email, str)
        and re.fullmatch(r"[^@\s<>]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", email)
        and email.partition("@")[2].casefold() != EMAIL_DOMAIN
    ):
        result["contactEmail"] = email
    return result


async def role_set(directory: Directory, user: Row) -> Row:
    return {
        "direct": await directory.refs(user.get("roles"), "role"),
        "inherited": await directory.refs(user.get("inheritedRoles"), "role"),
    }


async def domains(directory: Directory, key: str) -> list[Row]:
    user = await directory.entity("user", key, "domains")
    result: list[Row] = []
    for domain in await directory.refs(user.get("domains"), "domain"):
        fqn = domain.get("fullyQualifiedName")
        if not isinstance(fqn, str) or not fqn.strip():
            raise invalid()
        result.append({"fqn": fqn, "name": domain["name"]})
    return result


async def default_persona(directory: Directory, key: str, assignments: Row) -> Row:
    user = await directory.entity("user", key, "defaultPersona")
    if "defaultPersona" not in user:
        raise invalid()
    default = user["defaultPersona"]
    if default is None:
        return {"state": "ready", "value": None}
    default = rows([default])[0]
    if default.get("type") != "persona" or default.get("deleted"):
        raise invalid()
    if assignments["state"] != "ready":
        return assignments
    # 复用同一次请求中已核权、已判重的标签，不把系统回退或过期引用补成直接授权。
    pid = entity_id(default)
    held = assignments["value"]
    for label in [*held["direct"], *(item["persona"] for item in held["inherited"])]:
        if label["id"] == pid:
            return {"state": "ready", "value": label}
    return {"state": "denied"}
