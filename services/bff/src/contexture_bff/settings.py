"""bff 配置：在公共库配置之上增加会话与登录相关字段。"""

from pydantic import Field, field_validator

from contexture_core.config import CoreSettings


class BffSettings(CoreSettings):
    service_name: str = "bff"
    client_id: str = "contexture-bff"
    token_audience: str = "contexture-bff"  # noqa: S105 受众，不是凭证

    # 织境 Web 的对外地址，用于登录回调 {public_url}/bff/v1/auth/callback
    public_url: str = "http://localhost:8080"
    # 会话库（PostgreSQL 的独占 database bff），如 postgresql+asyncpg://bff:***@host/bff
    database_url: str = ""
    session_cookie: str = "ctx_session"
    session_ttl_seconds: int = 8 * 3600
    login_ttl_seconds: int = 600
    session_cleanup_interval_seconds: int = 600
    # 受信进程配置。必须早于 /bff/ 的 60s 路由上限，部署缩短时另行核准。
    member_aggregate_timeout_seconds: float | None = Field(
        default=None, gt=0, lt=60, allow_inf_nan=False
    )
    # 005：以用户委托令牌调用 OpenMetadata 的受众（research R5）
    om_audience: str = "contexture-openmetadata"
    # 005 research R13：登录与会话刷新时在 OM 建档用户并同步团队（OM 不可用则登录失败）。
    # 仅不涉及 OM 的身份集成测试关闭
    om_user_sync: bool = True
    # 044：本部署对应的 Keycloak 组织别名（必填，所有环境；spec FR-008）。
    # 登录只请求 organization:<别名>，令牌中没有该组织即拒绝登录
    keycloak_organization: str

    @field_validator("member_aggregate_timeout_seconds", mode="before")
    @classmethod
    def validate_member_timeout(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("成员聚合时限不能是布尔值")
        return value

    @property
    def redirect_uri(self) -> str:
        return f"{self.public_url.rstrip('/')}/bff/v1/auth/callback"

    @property
    def cookie_secure(self) -> bool:
        return self.public_url.startswith("https://")
