import { useSyncExternalStore } from "react";
type Owner = { tenant_id: string; user_id: string };
const key = (u: Owner) =>
  "settings.compact.v1." + JSON.stringify([u.tenant_id, u.user_id]);
const temporary = new Map<string, boolean>();
export function readCompact(u: Owner) {
  try {
    return localStorage.getItem(key(u)) === "true";
  } catch {
    return false;
  }
}
export function writeCompact(u: Owner, value: boolean) {
  let saved = true;
  try {
    localStorage.setItem(key(u), String(value));
    temporary.delete(key(u));
  } catch {
    temporary.set(key(u), value);
    saved = false;
  }
  window.dispatchEvent(new Event("compact-change"));
  return saved;
}
function subscribe(change: () => void) {
  window.addEventListener("compact-change", change);
  window.addEventListener("storage", change);
  return () => {
    window.removeEventListener("compact-change", change);
    window.removeEventListener("storage", change);
  };
}
export function useCompact(u: Owner) {
  return useSyncExternalStore(
    subscribe,
    () => temporary.get(key(u)) ?? readCompact(u),
  );
}
