// 织境界面文案：按模块拆分在 zh-CN/ 下（042 FR-065），此处汇总导出，调用点不变
import common from "./zh-CN/common";
import session from "./zh-CN/session";
import home from "./zh-CN/home";
import examples from "./zh-CN/examples";
import shell from "./zh-CN/shell";

export const zh = {
  ...common,
  ...session,
  ...home,
  ...examples,
  ...shell,
};
