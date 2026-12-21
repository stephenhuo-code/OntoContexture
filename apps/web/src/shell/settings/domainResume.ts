import type { ShellSession } from "@contexture/ts-api";
import type { AssetResume } from "./registry";
const key = "settings.assetResume";
export function scope(s: ShellSession) {
  return JSON.stringify([s.user.tenant_id, s.user.user_id, s.loginInstance]);
}
export function matches(a: ShellSession, b: ShellSession) {
  return (
    !!a.loginInstance &&
    scope(a) === scope(b) &&
    a.currentDomain?.fqn === b.currentDomain?.fqn
  );
}
function clean(filters: AssetResume): AssetResume | undefined {
  const { tab, keyword, type } = filters;
  if (
    (tab === "owned" || tab === "following") &&
    typeof keyword === "string" &&
    (type === undefined || typeof type === "string")
  )
    return { tab, keyword, type };
}
export function rememberDomain(
  s: ShellSession,
  domain: string | null,
  filters: AssetResume,
) {
  try {
    sessionStorage.removeItem(key);
    if (
      !s.loginInstance ||
      !/^[0-9a-f]{64}$/.test(s.loginInstance) ||
      !clean(filters)
    )
      return false;
    sessionStorage.setItem(
      key,
      JSON.stringify({ owner: scope(s), domain, filters: clean(filters) }),
    );
    return true;
  } catch {
    return false;
  }
}
export function takeDomain(s: ShellSession) {
  try {
    const raw = sessionStorage.getItem(key);
    sessionStorage.removeItem(key);
    if (!raw || !s.loginInstance) return;
    const saved = JSON.parse(raw);
    if (
      saved.owner === scope(s) &&
      saved.domain === (s.currentDomain?.fqn ?? null)
    )
      return clean(saved.filters);
  } catch {
    return undefined;
  }
}
