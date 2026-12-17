// 二级面板（FR-017–FR-021、FR-024、FR-025）：按声明顺序显示二级项；未开放项标“未开放”、次要色、可点击；
// 上下文中心下方为快捷操作、最近查看、收藏与按标签分组的快速链接（由接入特性提供，未接入不取数）
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import { useSubPage } from "./integrations";
import type { ShellModule, SubItem } from "./modules";
import { ModuleBlocksView } from "./SubBlocks";
import { useShellSession } from "./ShellSessionProvider";

export interface SubProps {
  module: ShellModule;
  current: SubItem | null;
}

/** 已接入的二级项为开放，其余按声明（首版均为未开放） */
export function useAvailability(module: ShellModule, item: SubItem) {
  const page = useSubPage(module.id, item.id);
  return page ? "open" : item.availability;
}

export function itemClass(open: boolean) {
  return open ? "shell-item" : "shell-item is-not-open";
}

function SubCount({ module, item }: { module: ShellModule; item: SubItem }) {
  const page = useSubPage(module.id, item.id);
  const { session } = useShellSession();
  const count = page?.count;
  const query = useQuery({
    queryKey: [
      "session",
      "shell",
      "sub-count",
      module.id,
      item.id,
      session.currentDomain?.fqn ?? null,
    ],
    queryFn: ({ signal }) => count!(signal),
    enabled: !!item.countKey && !!count,
    retry: false,
    gcTime: 0,
  });
  if (!item.countKey || query.data === undefined) return null;
  return (
    <span className="sub-count" data-testid="sub-count">
      {query.data > 99 ? "99+" : query.data}
    </span>
  );
}

function SubLink({
  module,
  item,
  current,
}: {
  module: ShellModule;
  item: SubItem;
  current: boolean;
}) {
  const open = useAvailability(module, item) === "open";
  return (
    <Link
      to={item.path}
      className={itemClass(open)}
      data-sub={item.id}
      aria-current={current ? "page" : undefined}
    >
      <NavIcon name={item.icon} strokeWidth={1.5} />
      <span className="ellipsis">{item.label}</span>
      {open ? (
        <SubCount module={module} item={item} />
      ) : (
        <span className="not-open-tag">{zh.shell.notOpenTag}</span>
      )}
    </Link>
  );
}

export function SubPanel({
  module,
  current,
  collapse,
}: SubProps & { collapse: () => void }) {
  const label = zh.shell.collapseSub(module.label);
  return (
    <nav className="sub-panel" aria-label={zh.shell.subNav(module.label)}>
      <div className="sub-head">
        <span className="ellipsis">{module.label}</span>
        <button
          type="button"
          className="icon-button"
          aria-label={label}
          title={label}
          onClick={collapse}
        >
          <NavIcon name="panel-left" strokeWidth={1.5} />
        </button>
      </div>
      <div className="shell-scroll">
        <ul className="shell-list">
          {module.subItems?.map((item) => (
            <li key={item.id}>
              <SubLink
                module={module}
                item={item}
                current={item.id === current?.id}
              />
            </li>
          ))}
        </ul>
        {module.id === "context-center" && <ModuleBlocksView module={module} />}
      </div>
    </nav>
  );
}
