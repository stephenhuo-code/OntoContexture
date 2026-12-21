import { useQuery } from "@tanstack/react-query";
import { type ReactNode } from "react";
import { bff } from "../../api";
import { scope } from "./domainResume";
import { useShellSession } from "../ShellSessionProvider";
import type { SectionContext } from "./registry";
import type { SettingsPermissions, SettingsProfile } from "@contexture/ts-api";
type Payload = { profile: SettingsProfile; permissions: SettingsPermissions };
export function Projection<K extends keyof Payload>({
  section,
  ctx,
  children,
}: {
  section: K;
  ctx: SectionContext;
  children: (data: Payload[K], reload: () => void) => ReactNode;
}) {
  const { session } = useShellSession();
  const query = useQuery({
    queryKey: ["session", "settings", scope(session), section, ctx.epoch],
    queryFn: async ({ signal }) => {
      const { data, response } =
        section === "profile"
          ? await bff.GET("/bff/v1/settings/profile", {
              signal,
              cache: "no-store",
            })
          : await bff.GET("/bff/v1/settings/permissions", {
              signal,
              cache: "no-store",
            });
      if (signal.aborted || ctx.signal.aborted) throw Error();
      if (response.status === 401 || response.status === 403)
        window.dispatchEvent(new Event("settings-expired"));
      if (!data) throw Error("读取失败");
      return data as Payload[K];
    },
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });
  const reload = () => void query.refetch();
  if (query.isFetching)
    return (
      <p className="account-message" role="status">
        加载中…
      </p>
    );
  if (!query.data || query.isError)
    return (
      <p className="account-message" role="alert">
        加载失败 <button onClick={reload}>重试</button>
      </p>
    );
  return children(query.data, reload);
}
export function Unavailable({
  status,
  name,
  reload,
}: {
  status: string;
  name: string;
  reload: () => void;
}) {
  return (
    <p className="account-message" role="alert">
      {status === "denied" ? (
        "无权查看" + name
      ) : status === "unconfigured" ? (
        name + "待配置，请联系管理员"
      ) : (
        <>
          {name}读取失败 <button onClick={reload}>重试</button>
        </>
      )}
    </p>
  );
}
export function display(ref: {
  displayName?: string;
  name?: string;
  id: string;
}) {
  return ref.displayName || ref.name || ref.id;
}
