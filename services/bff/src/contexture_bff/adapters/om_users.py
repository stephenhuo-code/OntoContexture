"""织境登录时在 OpenMetadata 建档用户并同步团队成员（005 research R13；044 data-model“同步”）。

OM 的 API 调用不建档、不按令牌声明入组（只有 OM 自身界面登录才会），因此由 BFF
在织境登录回调与会话刷新时：
- 以 ``contexture-bff`` 服务账号（client credentials；OM 中为普通用户，角色
ContextureUserProvisioner）调用 OM；
- 用户不存在且需要入任何团队时创建（用户名 = preferred_username）；
- 应在的团队 = 令牌织境角色对应的职能团队（admin、ai-engineer）
  + 令牌 ``groups`` 中各组完整路径派生的组织团队（044，规则见 contexture_bff.identity）；
  加入应在的、移出不应在的；已一致时不写；
- 只在“别名--”开头的团队与职能团队范围内移出，其他团队永不改动（044 FR-004）；
- 不建团队、不改团队属性，权限仍只有 team EditUsers（044 FR-005）；
- 组没有对应团队、团队不是 Group、组名派生不合法：跳过并回调 ``on_skip``，不阻断登录（044 FR-006）；
令牌没有 ``groups`` 声明：回调 ``on_skip(None, "groups_claim_missing")``，移出全部组织团队。
OM 或 Keycloak 不可用时抛出 ``upstream.unavailable``；
成员写入失败抛出 ``auth.om_provision_failed``，登录失败，不静默跳过（FR-007）。
"""

import json
import time
from collections.abc import Callable, Iterable
from typing import Any, cast
from urllib.parse import quote

import httpx

from contexture_bff.identity import FUNCTION_TEAMS, in_scope, team_name
from contexture_core import telemetry
from contexture_core.errors import ContextureError, UpstreamUnavailable

TEAMS = FUNCTION_TEAMS
EMAIL_DOMAIN = "contexture.local"  # 与 OM authorizer.principalDomain 一致

OnSkip = Callable[[str | None, str], None]


class OmUserSync:
    def __init__(
        self,
        *,
        om_url: str,
        token_url: str,
        client_id: str,
        client_secret: str,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self.base = f"{om_url.rstrip('/')}/api/v1"
        self.token_url = token_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = http or telemetry.traced_client(timeout=15)
        self._token: tuple[str, float] | None = None

    async def _service_token(self) -> str:
        if self._token and self._token[1] > time.monotonic():
            return self._token[0]
        try:
            resp = await self.http.post(
                self.token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
            )
        except httpx.HTTPError as exc:
            raise UpstreamUnavailable("Keycloak 不可用", details={"upstream": "keycloak"}) from exc
        if resp.status_code != 200:
            raise UpstreamUnavailable("无法取得 BFF 服务账号令牌", details={"upstream": "keycloak"})
        body = resp.json()
        self._token = (
            str(body["access_token"]),
            time.monotonic() + float(body.get("expires_in", 60)) - 30,
        )
        return self._token[0]

    async def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        token = await self._service_token()
        headers = {"Authorization": f"Bearer {token}", **kwargs.pop("headers", {})}
        try:
            resp = await self.http.request(method, f"{self.base}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise UpstreamUnavailable(
                "OpenMetadata 不可用", details={"upstream": "openmetadata"}
            ) from exc
        if resp.status_code >= 500:
            raise UpstreamUnavailable("OpenMetadata 不可用", details={"upstream": "openmetadata"})
        return resp

    @staticmethod
    def _failed(message: str) -> ContextureError:
        return ContextureError("auth.om_provision_failed", message, status_code=502)

    async def _get_user(self, username: str) -> dict[str, Any] | None:
        resp = await self._call(
            "GET", f"/users/name/{quote(username, safe='')}", params={"fields": "teams"}
        )
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise self._failed(f"无法读取 OpenMetadata 用户 {username}")
        return resp.json()

    async def _create_user(self, username: str) -> dict[str, Any]:
        """建档并返回用户；并发首次登录时另一请求已先建档（409），改为重读该用户。"""
        resp = await self._call(
            "POST", "/users", json={"name": username, "email": f"{username}@{EMAIL_DOMAIN}"}
        )
        if resp.status_code == 409:
            existing = await self._get_user(username)
            if existing is not None:
                return existing
        if resp.status_code >= 400:
            raise self._failed(f"无法在 OpenMetadata 中建档用户 {username}")
        return resp.json()

    async def _get_team(self, name: str) -> dict[str, Any] | None:
        resp = await self._call("GET", f"/teams/name/{quote(name, safe='')}")
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise self._failed(f"OpenMetadata 团队 {name} 不可用")
        return resp.json()

    async def _add(self, team: dict[str, Any], uid: str) -> None:
        ops = [{"op": "add", "path": "/users/0", "value": {"id": uid, "type": "user"}}]
        resp = await self._call(
            "PATCH",
            f"/teams/{team['id']}",
            content=json.dumps(ops).encode(),
            headers={"Content-Type": "application/json-patch+json"},
        )
        if resp.status_code >= 400:
            raise self._failed(f"无法同步 OpenMetadata 团队 {team['name']}")

    async def _remove(self, name: str, tid: str, uid: str) -> None:
        resp = await self._call("DELETE", f"/teams/{tid}/users/{uid}")
        if resp.status_code >= 400 and resp.status_code != 404:  # 404：已被并发移出
            raise self._failed(f"无法同步 OpenMetadata 团队 {name}")

    async def sync(
        self,
        username: str,
        roles: Iterable[str],
        groups: Iterable[str] | None,
        *,
        alias: str,
        on_skip: OnSkip,
    ) -> None:
        wanted_func = set(roles) & set(TEAMS)
        wanted_org: dict[str, str] = {}  # 团队名 -> 组路径
        if groups is None:
            on_skip(None, "groups_claim_missing")
        else:
            for path in groups:
                name = team_name(alias, path)
                if name is None:
                    on_skip(path, "invalid_group_name")
                else:
                    wanted_org.setdefault(name, path)
        user = await self._get_user(username)
        if user is None:
            # 无需入任何团队且 OM 中尚无此用户：无需建档
            if not (wanted_func or wanted_org):
                return
            user = await self._create_user(username)
        uid = str(user["id"])
        teams = cast("list[dict[str, Any]]", user.get("teams") or [])
        current = {str(t["name"]): str(t["id"]) for t in teams}
        wanted = wanted_func | set(wanted_org)
        for name in sorted(wanted - set(current)):
            team = await self._get_team(name)
            if name in wanted_org and (team is None or team.get("teamType") != "Group"):
                on_skip(wanted_org[name], "team_missing" if team is None else "team_not_group")
                continue
            if team is None:
                raise self._failed(f"OpenMetadata 团队 {name} 不可用")
            await self._add(team, uid)
        for name, tid in sorted(current.items()):
            if name not in wanted and in_scope(alias, name):
                await self._remove(name, tid, uid)
