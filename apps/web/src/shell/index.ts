// 外壳对各特性的公共出口（FR-020、FR-060、FR-061）
export { WriteOutcomeNotice } from "./feedback/WriteOutcomeNotice";
export { ErrorNotice } from "./feedback/ErrorNotice";
export {
  registerModuleBlocks,
  registerSubPage,
  type BlockLink,
  type LinkGroup,
  type ModuleBlocks,
  type QuickActionId,
  type SubPage,
} from "./integrations";
export { invalidateTaskCount } from "./inbox/useTaskCount";
export { useShellSession } from "./ShellSessionProvider";
export { PageHead } from "./ShellLayout";
