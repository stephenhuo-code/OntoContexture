import { PageState } from "@contexture/ui";
import { useLocation, useNavigate } from "react-router";
import { zh } from "../i18n/zh-CN";
import { useSubPage } from "../shell/integrations";
import { matchRoute } from "../shell/modules";
import { PageHead } from "../shell/ShellLayout";
import { NotFoundPage } from "./NotFoundPage";

/**
 * “未开放”页（042 FR-022）：页头为“模块名 + 页面名”，状态为“<页面名>尚未开放”，不显示特性编号。
 * 不传 title 时按地址从模块声明取名称；地址不属于任何已声明二级项时为 404。
 */
export function NotOpenPage({
  module,
  title,
  state,
}: {
  module?: string;
  title?: string;
  /** 状态标题中的页面名，默认与页头相同 */
  state?: string;
}) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const match = matchRoute(pathname);
  const page = title ?? match.sub?.label;
  // 接入特性开放了该二级项：同一路径显示真实页面（FR-020）
  const integrated = useSubPage(match.module?.id, match.sub?.id);
  if (!title && integrated) return <>{integrated.element}</>;
  if (!page) return <NotFoundPage />;
  return (
    <>
      <PageHead module={title ? module : match.module?.label} title={page} />
      <div className="page-body">
        <PageState
          kind="not_open"
          title={zh.shell.pageNotOpen(state ?? page)}
          description={zh.shell.notOpenDescription}
          actionLabel={zh.home}
          action={() => navigate("/home")}
        />
      </div>
    </>
  );
}
