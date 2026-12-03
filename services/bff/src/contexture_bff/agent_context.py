"""页面上下文前缀（007 data-model「页面上下文前缀」，research R5）。

用户消息正文 = 前缀行 + 空行 + 用户文字，前缀为 ``[页面上下文] <实体类型中文名> <显示名> · <FQN>``。
只有第一行完全匹配时才识别为上下文；不附带上下文而用户文字第一行恰好形如前缀时，正文前加一个空行，避免误识别。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from contexture_core.errors import ContextureError

PREFIX = "[页面上下文]"
MAX_FQN = 1024
MAX_DISPLAY_NAME = 256

# 与前端 apps/web/src/features/assets/labels.ts 的 TYPE_LABEL 一致（006 EntityType 全量）
TYPE_LABEL: dict[str, str] = {
    "table": "数据表",
    "tableColumn": "列",
    "storedProcedure": "存储过程",
    "databaseSchema": "Schema",
    "database": "数据库",
    "chart": "图表",
    "dashboard": "仪表板",
    "dashboardDataModel": "仪表板数据模型",
    "pipeline": "工作流",
    "topic": "消息主题",
    "container": "存储容器",
    "directory": "目录",
    "file": "文件",
    "spreadsheet": "电子表格",
    "worksheet": "工作表",
    "searchIndex": "搜索索引",
    "mlmodel": "机器学习模型",
    "dataProduct": "数据产品",
    "metric": "指标",
    "glossaryTerm": "业务术语",
    "tag": "分类标签",
    "apiCollection": "API集合",
    "apiEndpoint": "API端点",
    "page": "页面",
}
_TYPE_BY_LABEL = {label: key for key, label in TYPE_LABEL.items()}
_LINE = re.compile(r"^\[页面上下文\] (\S+) (.+) · ([^\n]+)$")


@dataclass(frozen=True)
class PageContext:
    entity_type: str
    fqn: str
    display_name: str
    kind: str = "asset"


class InvalidContext(ContextureError):
    def __init__(self, message: str) -> None:
        super().__init__("agent.invalid_context", message, status_code=422)


def _validate(ctx: PageContext) -> None:
    if ctx.entity_type not in TYPE_LABEL:
        raise InvalidContext("不支持的资产类型")
    if not ctx.fqn or len(ctx.fqn) > MAX_FQN or "\n" in ctx.fqn or "\r" in ctx.fqn:
        raise InvalidContext("资产完整名称无效")
    name = ctx.display_name
    if not name or len(name) > MAX_DISPLAY_NAME or "\n" in name or "\r" in name:
        raise InvalidContext("资产显示名无效")


def _parse_line(line: str) -> PageContext | None:
    m = _LINE.match(line)
    if not m or m.group(1) not in _TYPE_BY_LABEL:
        return None
    # 显示名可能含「 · 」：以最后一个分隔符切出 FQN
    rest = f"{m.group(2)} · {m.group(3)}"
    display_name, _, fqn = rest.rpartition(" · ")
    return PageContext(entity_type=_TYPE_BY_LABEL[m.group(1)], fqn=fqn, display_name=display_name)


def compose_message(text: str, ctx: PageContext | None) -> str:
    if ctx is None:
        first = text.split("\n", 1)[0]
        return "\n" + text if _parse_line(first) is not None else text
    _validate(ctx)
    line = f"{PREFIX} {TYPE_LABEL[ctx.entity_type]} {ctx.display_name} · {ctx.fqn}"
    return f"{line}\n\n{text}"


def parse_message(text: str) -> tuple[PageContext | None, str]:
    first, sep, rest = text.partition("\n")
    ctx = _parse_line(first)
    if ctx is not None and rest.startswith("\n"):
        return ctx, rest[1:]
    if first == "" and sep and _parse_line(rest.split("\n", 1)[0]) is not None:
        return None, rest  # compose_message 为避免误识别而下移的用户文字
    return None, text
