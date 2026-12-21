"""047 出站白名单。禁止携带上游对象、原始计数与隐藏身份。"""

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator
from pydantic.alias_generators import to_camel

Text = Annotated[str, Field(min_length=1)]
Count = Annotated[int, Field(strict=True, ge=0)]
Cursor = Annotated[str, Field(min_length=1, max_length=512, pattern=r"^[A-Za-z0-9_-]+$")]


class Projection(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)

    @model_validator(mode="after")
    def absent_or_non_null(self) -> Self:
        # 可选字段缺失与显式 null 不等价，只有 ready.value 按类型允许 null。
        if any(k != "value" and getattr(self, k) is None for k in self.model_fields_set):
            raise ValueError("未提供的可选字段应省略")
        return self


class Ref(Projection):
    id: UUID
    name: Text
    display_name: Text | None = None
    fully_qualified_name: Text | None = None


class UserRef(Ref):
    type: Literal["user"]


class TeamRef(Ref):
    type: Literal["team"]


class RoleRef(Ref):
    type: Literal["role"]


class DomainRef(Ref):
    type: Literal["domain"]


class PersonaLabel(Ref):
    type: Literal["persona"]
    disambiguate: StrictBool


class Ready[T](Projection):
    state: Literal["ready"]
    value: T


class Issue(Projection):
    state: Literal["denied", "unavailable"]


class RoleSet(Projection):
    direct: list[RoleRef]
    inherited: list[RoleRef]


class MemberProfile(Projection):
    user: UserRef
    contact_email: str | None = None
    is_admin: StrictBool | None = None


class MemberRow(MemberProfile):
    teams: list[TeamRef] | None = None
    roles: Ready[RoleSet] | Issue | None = None


class Inherited(Projection):
    persona: PersonaLabel
    sources: list[TeamRef]


class PersonaSet(Projection):
    direct: list[PersonaLabel]
    inherited: list[Inherited]


class DirectoryDomain(Projection):
    """公共 DomainRef，区别于资产摘要的 MemberDomainRef。"""

    fqn: str
    name: str


class MemberDetail(MemberProfile):
    domains: Ready[list[DirectoryDomain]] | Issue | None = None
    default_persona: Ready[PersonaLabel | None] | Issue | None = None
    description: str | None = None
    teams: Ready[list[TeamRef]] | Issue
    roles: Ready[RoleSet] | Issue
    personas: Ready[PersonaSet] | Issue


class TeamNode(Projection):
    team: TeamRef
    team_type: Literal["BusinessUnit", "Division", "Department", "Group"]
    path: list[UUID] = Field(min_length=1)
    has_visible_children: StrictBool
    description: str | None = None
    child_count: Count | None = None
    user_count: Count | None = None
    asset_count: Count | None = None

    @model_validator(mode="after")
    def validate_node(self) -> Self:
        if self.asset_count is not None and self.team_type != "Group":
            raise ValueError("仅组提供资产数")
        if self.path[-1] != self.team.id or len(set(self.path)) != len(self.path):
            raise ValueError("无效路径")
        return self


class EntityReference(Projection):
    id: UUID
    type: Text
    name: str | None = None
    display_name: str | None = None
    fully_qualified_name: str | None = None


class TeamProfile(Projection):
    description: str | None = None
    email: str | None = None
    subscription: str | None = None
    domains: list[DirectoryDomain] | None = None
    owners: list[EntityReference] | None = None
    user_count: Count | None = None


class MemberOrganization(TeamProfile):
    name: str | None = None


class TeamDetail(TeamProfile):
    node: TeamNode
    default_roles: Ready[list[RoleRef]] | Issue
    default_persona: Ready[PersonaLabel | None] | Issue | None = None

    @model_validator(mode="after")
    def validate_group(self) -> Self:
        if (self.node.team_type == "Group") != (self.default_persona is not None):
            raise ValueError("仅组提供默认 Persona")
        return self


class TeamAsset(Projection):
    id: UUID
    name: Text
    display_name: Text | None = None
    fqn: Text
    entity_type: Literal[
        "table",
        "storedProcedure",
        "databaseSchema",
        "database",
        "chart",
        "dashboard",
        "dashboardDataModel",
        "pipeline",
        "topic",
        "container",
        "directory",
        "file",
        "spreadsheet",
        "worksheet",
        "searchIndex",
        "mlmodel",
        "dataProduct",
        "metric",
        "glossaryTerm",
        "tag",
        "apiCollection",
        "apiEndpoint",
        "page",
    ]


class TeamAssetSummary(Projection):
    asset: TeamAsset
    domains: Ready[list[DomainRef]] | Issue
    teams: Ready[list[TeamRef]] | Issue
    users: Ready[list[UserRef]] | Issue | None = None


class Page[T](Projection):
    items: list[T]
    next: Cursor | None = None


class Assets(Page[TeamAsset]):
    state: Literal["ready"]


class Unverified(Projection):
    state: Literal["unverified"]
