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
  const [access, set] = useState<SettingsAccess>();
  useEffect(() => {
    const controller = new AbortController();
    void readAccess(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set(data);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return access;
}
