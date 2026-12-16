// 二级图标条（FR-015）
import { Tooltip } from "@contexture/ui";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import type { ShellModule, SubItem } from "./modules";
import { itemClass, useAvailability, type SubProps } from "./SubPanel";

/** 二级图标条：只显示有图标的静态项、展开入口与当前项指示（FR-015 表后说明） */
export function SubRail({
  module,
  current,
  expand,
}: SubProps & { expand: () => void }) {
  const label = zh.shell.expandSub(module.label);
  return (
    <nav
      className="sub-rail"
      aria-label={zh.shell.subNavCollapsed(module.label)}
    >
      <Tooltip content={label}>
        <button
          type="button"
          className="icon-button"
          aria-label={label}
          onClick={expand}
        >
          <NavIcon name="panel-right" strokeWidth={1.5} />
        </button>
      </Tooltip>
      <ul className="shell-list shell-scroll">
        {module.subItems?.map((item) => (
          <li key={item.id}>
            <RailLink
              module={module}
              item={item}
              current={item.id === current?.id}
            />
          </li>
        ))}
      </ul>
    </nav>
  );
}

function RailLink({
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
    <Tooltip content={open ? item.label : zh.shell.notOpenHint(item.label)}>
      <Link
        to={item.path}
        className={itemClass(open)}
        data-sub={item.id}
        aria-label={item.label}
        aria-current={current ? "page" : undefined}
      >
        <NavIcon name={item.icon} strokeWidth={1.5} />
      </Link>
    </Tooltip>
  );
}
