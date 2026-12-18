"""048 浏览器边界。仅接受本人的 Web 会话与固定结构的检索条件。"""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from contexture_bff.adapters.om_search import ENTITY_TYPES, MAX_KEYWORD
from contexture_bff.api.deps import session_row, settings
from contexture_bff.api.sources import WebContext
from contexture_bff.app.my_data import unconfigured
from contexture_core.errors import ContextureError, InvalidToken


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, alias_generator=to_camel)


class Search(ClosedModel):
    tab: Literal["owned", "following"]
    page: int = Field(ge=1, le=400)
    keyword: str = Field(default="", max_length=MAX_KEYWORD)
    type: str | None = None
    prior_prefix: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @field_validator("keyword", mode="before")
    @classmethod
    def normalize(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_query(self) -> Self:
        if "type" in self.model_fields_set and self.type not in ENTITY_TYPES:
            raise ValueError("不支持的资产类型")
        if (self.page > 1) != (self.prior_prefix is not None) or (
            self.page == 1 and "prior_prefix" in self.model_fields_set
        ):
            raise ValueError("请从首页重新检索")
        return self


class Asset(ClosedModel):
    entity_type: str
    id: str = Field(min_length=1)
    fqn: str = Field(min_length=1)
    parent_table_id: str | None = None

    @model_validator(mode="after")
    def validate_reference(self) -> Self:
        if self.entity_type not in ENTITY_TYPES:
            raise ValueError("不支持的资产类型")
        if self.entity_type == "tableColumn":
            if self.id != self.fqn or not self.parent_table_id:
                raise ValueError("列引用不完整")
            self.parent_table_id = str(UUID(self.parent_table_id))
        else:
            if "parent_table_id" in self.model_fields_set:
                raise ValueError("非列资产不应有父表")
            self.id = str(UUID(self.id))
        return self


class Selection(ClosedModel):
    search: Search
    asset: Asset


async def require_session(request: Request, response: Response, ctx: WebContext) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    row = await session_row(request)
    if row is None:
        raise InvalidToken()
    cfg = settings(request)
    if ctx.tenant_id != cfg.tenant_id or not ctx.user_id or ctx.user_id != row[1].user_id:
        raise ContextureError("mydata.denied", "无权访问", status_code=403)
    origin = request.headers.get("origin")
    if (
        (origin is not None and origin != cfg.public_url.rstrip("/"))
        or (request.method != "GET" and not origin)
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise ContextureError("mydata.denied", "请求来源不匹配", status_code=403)
    if (
        request.query_params
        or (request.method != "POST" and await request.body())
        or (
            "x-my-data-recheck" in request.headers
            and not (request.method == "GET" and request.url.path.endswith("/follow"))
        )
    ):
        raise ContextureError("mydata.invalid", "不支持的请求参数", status_code=422)


router = APIRouter(prefix="/bff/v1/my-data", dependencies=[Depends(require_session)])


@router.post("/search", operation_id="searchMyData")
async def search(body: Search) -> dict[str, Any]:
    raise unconfigured()


@router.get("/stats", operation_id="getMyDataStats")
async def stats() -> dict[str, Any]:
    raise unconfigured()


@router.post("/summary", operation_id="getMyDataSummary")
async def summary(body: Selection) -> dict[str, Any]:
    raise unconfigured()


@router.get("/tables/{tableId}/follow", operation_id="getMyDataFollow")
async def follow_state(table_id: Annotated[UUID, Path(alias="tableId")]) -> dict[str, Any]:
    raise unconfigured()


@router.put("/tables/{tableId}/follow", operation_id="followMyDataTable")
@router.delete("/tables/{tableId}/follow", operation_id="unfollowMyDataTable")
async def change_follow(table_id: Annotated[UUID, Path(alias="tableId")]) -> dict[str, Any]:
    # G4 尚未证实。不调用 OM 写接口。
    raise unconfigured()
