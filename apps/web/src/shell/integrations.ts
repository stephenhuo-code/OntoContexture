// 模块接入点（FR-020、FR-025）：后续特性在所属模块开放二级项、接入计数与区块，无须改动外壳布局。
// 未注册即“未开放”：显示未开放页、不发任何计数或区块请求；撤回（调用注册返回的函数）后恢复。
import { useSyncExternalStore, type ReactNode } from "react";

export interface SubPage {
  /** 同一路径下替换“未开放”页的真实页面 */
  element: ReactNode;
  /** 二级项声明了 countKey 时由接入特性提供；失败或未返回时不显示徽标（FR-019） */
  count?: (signal: AbortSignal) => Promise<number>;
}

export interface BlockLink {
  id: string;
  label: string;
  to: string;
}

export interface LinkGroup {
  tag: string;
  links: BlockLink[];
}

export type QuickActionId = "upload" | "article" | "link";

export interface ModuleBlocks {
  /** 已开放的快捷操作（039、038、041 接入） */
  quickActions?: Partial<Record<QuickActionId, () => void>>;
  recent?: (signal: AbortSignal) => Promise<BlockLink[]>;
  favorites?: (signal: AbortSignal) => Promise<BlockLink[]>;
  /** 按标签分组的快速链接（041）；空组不显示 */
  linkGroups?: (signal: AbortSignal) => Promise<LinkGroup[]>;
}

const pages = new Map<string, SubPage>();
const blocks = new Map<string, ModuleBlocks>();
const listeners = new Set<() => void>();
let version = 0;

function changed() {
  version += 1;
  listeners.forEach((l) => l());
}

const pageKey = (moduleId: string, subId: string) => `${moduleId}/${subId}`;

/** 开放一个二级项；返回撤回函数 */
export function registerSubPage(
  moduleId: string,
  subId: string,
  page: SubPage,
): () => void {
  const key = pageKey(moduleId, subId);
  pages.set(key, page);
  changed();
  return () => {
    if (pages.get(key) === page) pages.delete(key);
    changed();
  };
}

/** 为模块接入二级面板区块；返回撤回函数 */
export function registerModuleBlocks(
  moduleId: string,
  value: ModuleBlocks,
): () => void {
  blocks.set(moduleId, value);
  changed();
  return () => {
    if (blocks.get(moduleId) === value) blocks.delete(moduleId);
    changed();
  };
}

function useVersion() {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => version,
  );
}

export function useSubPage(moduleId?: string, subId?: string) {
  useVersion();
  return moduleId && subId ? pages.get(pageKey(moduleId, subId)) : undefined;
}

export function useModuleBlocks(moduleId: string) {
  useVersion();
  return blocks.get(moduleId);
}
