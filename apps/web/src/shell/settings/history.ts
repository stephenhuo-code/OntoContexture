import type { Target } from "./registry";
export const titles = {
  profile: "个人资料",
  permissions: "权限",
  preferences: "偏好设置",
  personas: "Persona 管理",
  navigation: "Persona 导航",
  members: "成员与团队",
  properties: "自定义属性",
  assets: "我的数据与关注",
};
export type Frame = {
  target: Target;
  restored?: unknown;
  scroll?: number;
  focus?: number;
};
export function anchor(): Target | undefined {
  const section = location.hash.slice(1);
  if (Object.hasOwn(titles, section)) return { section } as Target;
  if (section.startsWith("settings/") || section === "settings")
    return { section: "profile" };
}
export function replace(hash: string) {
  history.replaceState(
    history.state,
    "",
    location.pathname + location.search + hash,
  );
}
export function controls(el: HTMLElement) {
  return Array.from(
    el.querySelectorAll<HTMLElement>(
      'button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]',
    ),
  ).filter((node) => !node.closest("[inert]"));
}

// 重新核权并异步挂载后才可恢复；用户移动焦点或页面失效即停止。
export function restorePosition(
  body: HTMLElement,
  panel: HTMLElement,
  frame: Frame,
) {
  const observer = new MutationObserver(restore);
  function restore() {
    if (document.activeElement !== panel) {
      observer.disconnect();
      return;
    }
    body.scrollTop = frame.scroll ?? 0;
    const index = frame.focus ?? -1;
    const destination = controls(body)[index];
    if (destination) {
      observer.disconnect();
      destination.focus({ preventScroll: true });
    } else if (index < 0 && body.scrollTop === (frame.scroll ?? 0))
      observer.disconnect();
  }
  observer.observe(body, { childList: true, subtree: true });
  restore();
  return () => observer.disconnect();
}
