// 侧栏一级项：按会话中的侧栏定制顺序显示已登记模块（US2 起加入“更多”）
import type { ShellNavigation } from "@contexture/ts-api";
import { Tooltip } from "@contexture/ui";
import { Link } from "react-router";
import { NavIcon } from "./icons";
import { moduleById, type ShellModule } from "./modules";

export function visibleModules(navigation: ShellNavigation): ShellModule[] {
  return navigation.items.flatMap((item) => {
    if (item.type !== "module") return [];
    const module = moduleById(item.id);
    return module ? [module] : [];
  });
}

export function ModuleLink({
  module,
  current,
  rail,
}: {
  module: ShellModule;
  current: boolean;
  rail: boolean;
}) {
  const link = (
    <Link
      to={module.entry}
      className="shell-item"
      data-module={module.id}
      aria-current={current ? "page" : undefined}
      aria-label={rail ? module.label : undefined}
    >
      <NavIcon name={module.icon} strokeWidth={1.5} />
      {!rail && <span className="ellipsis">{module.label}</span>}
    </Link>
  );
  return (
    <li>{rail ? <Tooltip content={module.label}>{link}</Tooltip> : link}</li>
  );
}
