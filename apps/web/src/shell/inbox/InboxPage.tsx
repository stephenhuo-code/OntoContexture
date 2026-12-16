// 个人空间（FR-052，D3 甲）：只有“待办”标签；008 合入前内容区为“待办尚未开放”
import { PageState } from "@contexture/ui";
import { useNavigate } from "react-router";
import { zh } from "../../i18n/zh-CN";
import { PageHead } from "../ShellLayout";
import { badgeText } from "./badge";
import { useTaskCount } from "./useTaskCount";

const t = zh.shell.inbox;

export function InboxPage() {
  const navigate = useNavigate();
  const open = useTaskCount();
  return (
    <>
      <PageHead title={t.label} />
      <div className="page-body">
        <div role="tablist" aria-label={t.label} className="inbox-tabs">
          <button
            type="button"
            role="tab"
            aria-selected="true"
            className="inbox-tab"
          >
            {t.tasks}
            {open > 0 && <span className="ctx-badge">{badgeText(open)}</span>}
          </button>
        </div>
        <div role="tabpanel" aria-label={t.tasks}>
          <PageState
            kind="not_open"
            title={zh.shell.pageNotOpen(t.tasks)}
            description={t.notOpen(open)}
            actionLabel={zh.home}
            action={() => navigate("/home")}
          />
        </div>
      </div>
    </>
  );
}
