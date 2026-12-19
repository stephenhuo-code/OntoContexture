import { useEffect, useState } from "react";
import type { SettingsAccess } from "@contexture/ts-api";
import { bff } from "../../api";
import type { Target } from "./registry";
export function launch(target: Target) {
  window.dispatchEvent(new CustomEvent("settings-open", { detail: target }));
}
export async function readAccess(signal: AbortSignal) {
  const { data, response } = await bff.GET("/bff/v1/settings/access", {
    signal,
    cache: "no-store",
  });
  if (!signal.aborted && response.status === 401)
    window.dispatchEvent(new Event("settings-expired"));
  return data;
}
export function useMenuAccess() {
  // null 表示仍在核权。请求结束后即使失败也保留 042 独立导航的授权判断。
  const [access, set] = useState<SettingsAccess | undefined | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    void readAccess(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) set(undefined);
      });
    return () => controller.abort();
  }, []);
  return access;
}
