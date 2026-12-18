"""缺少 045 本人资格、公共审计或 OM 可见性证据时禁止放行。"""

from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from contexture_bff.adapters.om_search import ENTITY_TYPES, MAX_KEYWORD
from contexture_core.errors import ContextureError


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


def unconfigured() -> ContextureError:
    return ContextureError("mydata.unconfigured", "我的数据与关注尚未配置", status_code=503)
