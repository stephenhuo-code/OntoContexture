import type { ComponentType } from "react";
export type Section =
  | "profile"
  | "permissions"
  | "preferences"
  | "personas"
  | "navigation"
  | "members"
  | "properties"
  | "assets";
export type Target =
  | { section: "profile" | "permissions" | "preferences" | "properties" }
  | { section: "personas"; personaId?: string }
  | { section: "navigation"; personaId?: string }
  | { section: "members"; initialTeamId?: string; userId?: never }
  | { section: "members"; userId: string; initialTeamId?: never }
  | { section: "assets"; tab?: "owned" | "following" };
export type AssetResume = {
  tab: "owned" | "following";
  keyword: string;
  type?: string;
};
export type SectionContext = {
  target: Target;
  signal: AbortSignal;
  epoch: number;
  open: (target: Target) => void;
  back: () => void;
  close: () => void;
  openMember: (userId: string) => void;
  pushLayer: (dismiss: () => void) => () => void;
  remember: (state: unknown) => void;
  restored?: unknown;
  applyDomain: (domainFqn: string | null, resume: AssetResume) => Promise<void>;
};
export type ProfileExtensionProps = {
  signal: AbortSignal;
  epoch: number;
  pushLayer: SectionContext["pushLayer"];
  invalidateSelf: () => void;
};

type SectionComponent = ComponentType<SectionContext>;
type ExtensionComponent = ComponentType<ProfileExtensionProps>;
const sections = new Map<Section, SectionComponent>();
let extension: ExtensionComponent | undefined;
const listeners = new Set<() => void>();
let version = 0;
function notify() {
  version++;
  listeners.forEach((listener) => listener());
}
function disposable(remove: () => void) {
  let active = true;
  return () => {
    if (!active) return;
    active = false;
    remove();
    notify();
  };
}
export function registerSettingsSection(
  section: Section,
  component: SectionComponent,
) {
  if (sections.has(section)) throw new Error("设置分区已注册");
  sections.set(section, component);
  notify();
  return disposable(() => sections.delete(section));
}

export function registerProfileExtension(component: ExtensionComponent) {
  if (extension) throw new Error("个人扩展值已注册");
  extension = component;
  notify();
  return disposable(() => {
    extension = undefined;
  });
}

export const settingsRegistry = {
  section: (target: Section) => sections.get(target),
  extension: () => extension,
  subscribe: (listener: () => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
  getSnapshot: () => version,
};
