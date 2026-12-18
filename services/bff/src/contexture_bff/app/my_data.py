"""缺少 045 本人资格、公共审计或 OM 可见性证据时禁止放行。"""

from contexture_core.errors import ContextureError


def unconfigured() -> ContextureError:
    return ContextureError("mydata.unconfigured", "我的数据与关注尚未配置", status_code=503)
