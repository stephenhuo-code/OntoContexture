// 错误的公共反馈（FR-061）：403 显示权限错误与后端原文；读取失败显示错误码并可重试。不渲染任何示例数据
import { Button } from "@contexture/ui";
import { ApiFailure } from "../../api";
import { zh } from "../../i18n/zh-CN";

const t = zh.shell.outcome;

export function ErrorNotice({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const api = error instanceof ApiFailure ? error : null;
  const forbidden = api?.status === 403;
  return (
    <div role="alert" className="shell-notice">
      <div className="shell-notice-text">
        <strong>{forbidden ? t.forbidden : t.readFailed}</strong>
        <span>{api ? api.error.message : t.readFailedBody}</span>
        {api && (
          <small>
            {t.code}：{api.error.code}
            {api.error.trace_id ? ` · ${t.trace}：${api.error.trace_id}` : ""}
          </small>
        )}
      </div>
      {!forbidden && onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          {t.retry}
        </Button>
      )}
    </div>
  );
}
