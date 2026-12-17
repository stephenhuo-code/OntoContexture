"""044：Keycloak 组织与组 → OM 团队的派生规则（纯函数，无 I/O）。

规则见 specs/044-identity-alignment/contracts/team-name-derivation.md；
另行的初始化特性预建团队时 MUST 使用同一规则：
- 组织根团队（OM BusinessUnit）名称 = 组织别名；
- 组团队名 = 别名 + 对组完整路径每一段追加 ``--`` + 段名（段名原样保留）；
- 同步范围 = 以 ``别名--`` 开头的团队 + 职能团队（admin、ai-engineer）。
"""

import re
from collections.abc import Mapping
from typing import Any

FUNCTION_TEAMS = ("admin", "ai-engineer")
SEPARATOR = "--"
# OM 2.1.1 basic.json entityName：1–256 字符，不含 "::"、">"、'"' 与控制字符
_ENTITY_NAME = re.compile(r'^((?!::)[^>"\x00-\x1f])*$')
_MAX_NAME = 256


def team_name(alias: str, path: str) -> str | None:
    """组完整路径 → OM 团队名；不是完整路径、含空段或结果不合法时返回 None。"""
    if not path.startswith("/"):
        return None
    segments = path[1:].split("/")
    if not segments or any(not s for s in segments):
        return None
    name = alias + "".join(SEPARATOR + s for s in segments)
    if len(name) > _MAX_NAME or not _ENTITY_NAME.match(name):
        return None
    return name


def in_scope(alias: str, name: str) -> bool:
    """BFF 只在此范围内移出成员（spec FR-004）；组织根本身不在范围内。"""
    return name.startswith(alias + SEPARATOR) or name in FUNCTION_TEAMS


def has_organization(claims: Mapping[str, Any], alias: str) -> bool:
    """令牌 organization 声明是否含本部署组织。

    默认映射器为别名列表；开启 id / 属性选项时为以别名为键的对象（research E4 第 2 项）。
    其他形状一律视为不含。
    """
    value = claims.get("organization")
    if isinstance(value, list):
        return alias in value
    if isinstance(value, Mapping):
        return alias in value
    return False
