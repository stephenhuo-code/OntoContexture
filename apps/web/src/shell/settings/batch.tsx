import { useEffect, useState, useRef, type ComponentType } from "react";
import type { EntityType, SettingsAccess } from "@contexture/ts-api";
import { TYPE_LABEL } from "../../features/assets/labels";
import { DomainPicker } from "../DomainPicker";
import { useShellSession } from "../ShellSessionProvider";
import { useCapabilities } from "./SettingsHost";
import {
  registerProfileExtension,
  registerSettingsSection,
  type ProfileExtensionProps,
  type SectionContext,
} from "./registry";

type Resume = {
  tab: "owned" | "following";
  type?: EntityType;
  keyword?: string;
};
export type AssetProps = {
  scope: {
    session: string;
    tenant: string;
    user: string;
    persona: string | null;
    domain: string | null;
    membership: string;
    authorization: string;
    epoch: number;
  };
  signal: AbortSignal;
  restored?: Resume;
  pickDomain: () => Promise<string | null | undefined>;
  applyDomain: (domain: string | null, filters: Resume) => Promise<void>;
};
type MemberProps = SectionContext & {
  access?: SettingsAccess;
  domainFqn?: string | null;
};
export type Batch = {
  personas?: () => Promise<{ PersonasAdapter: ComponentType<SectionContext> }>;
  members?: () => Promise<{ MembersAdapter: ComponentType<MemberProps> }>;
  assets?: () => Promise<{
    assetsSection: { section: "assets"; component: ComponentType<AssetProps> };
  }>;
  properties?: () => Promise<{
    CustomPropertiesSection: ComponentType<SectionContext>;
    MyCustomPropertyValuesSection: ComponentType<ProfileExtensionProps>;
  }>;
};

// 只在宿主已准入后取模块，加载失败不能影响其他分区或个人资料。
function deferred<P extends { signal: AbortSignal }>(
  load: () => Promise<ComponentType<P>>,
) {
  return function Part(props: P) {
    const [Component, set] = useState<ComponentType<P>>();
    const [attempt, retry] = useState(0);
    const [error, fail] = useState(false);
    useEffect(() => {
      let disposed = false;
      void load()
        .then((component) => {
          if (!component) throw Error();
          if (!disposed && !props.signal.aborted) set(() => component);
        })
        .catch(() => {
          if (!disposed && !props.signal.aborted) fail(true);
        });
      return () => {
        disposed = true;
      };
    }, [attempt, props.signal]);
    if (error)
      return (
        <p role="alert">
          分区加载失败{" "}
          <button
            onClick={() => {
              fail(false);
              retry(attempt + 1);
            }}
          >
            重试
          </button>
        </p>
      );
    return Component ? (
      <Component {...props} />
    ) : (
      <p role="status">正在加载分区…</p>
    );
  };
}
function restored(ctx: SectionContext): Resume | undefined {
  const value = ctx.restored;
  if (
    value &&
    typeof value === "object" &&
    "tab" in value &&
    (value.tab === "owned" || value.tab === "following")
  ) {
    const type = "type" in value ? value.type : undefined;
    const keyword = "keyword" in value ? value.keyword : undefined;
    if (
      (type === undefined ||
        (typeof type === "string" && Object.hasOwn(TYPE_LABEL, type))) &&
      (keyword === undefined || typeof keyword === "string")
    )
      return { tab: value.tab, keyword, type: type as EntityType | undefined };
  }
  if (ctx.target.section === "assets" && ctx.target.tab)
    return { tab: ctx.target.tab };
}

function assetAdapter(Panel: ComponentType<AssetProps>) {
  return function AssetSection(ctx: SectionContext) {
    const { session } = useShellSession();
    const access = useCapabilities();
    const [picking, set] = useState(false);
    const pending = useRef<((choice?: string | null) => void) | undefined>(
      undefined,
    );
    useEffect(() => () => pending.current?.(), []);
    function pick() {
      return new Promise<string | null | undefined>((resolve) => {
        if (ctx.signal.aborted || pending.current) {
          resolve(undefined);
          return;
        }
        const remove = ctx.pushLayer(() => pending.current?.());
        const origin = document.activeElement;
        set(true);
        pending.current = (choice) => {
          pending.current = undefined;
          remove();
          set(false);
          resolve(choice);
          if (origin instanceof HTMLElement)
            requestAnimationFrame(() => {
              if (!ctx.signal.aborted && !pending.current) origin.focus();
            });
        };
      });
    }
    if (!session.loginInstance) return <p role="alert">无法核实当前登录会话</p>;
    return (
      <>
        <div
          style={{ display: "contents" }}
          ref={(el) => {
            el?.toggleAttribute("inert", picking);
          }}
        >
          <Panel
            signal={ctx.signal}
            restored={restored(ctx)}
            pickDomain={pick}
            scope={{
              session: session.loginInstance,
              tenant: session.user.tenant_id,
              user: session.user.user_id,
              persona: session.currentPersona.persona?.id ?? null,
              domain: session.currentDomain?.fqn ?? null,
              // 只用于当前视图失效，不能证明成员关系或授权。每个请求仍由 048 核实。
              membership: String(ctx.epoch),
              authorization: JSON.stringify(access),
              epoch: ctx.epoch,
            }}
            applyDomain={(domain, filters) =>
              ctx.applyDomain(domain, {
                ...filters,
                keyword: filters.keyword ?? "",
              })
            }
          />
        </div>
        {picking && (
          <DomainPicker
            onClose={() => pending.current?.()}
            onSelect={(choice) => pending.current?.(choice)}
          />
        )}
      </>
    );
  };
}
export function registerBatch({
  members,
  assets,
  personas,
  properties,
}: Batch) {
  const remove: (() => void)[] = [];
  if (members) {
    const Directory = deferred(async () => (await members()).MembersAdapter);
    remove.push(
      registerSettingsSection("members", function Members(ctx) {
        const { session } = useShellSession();
        const access = useCapabilities();
        return (
          <Directory
            {...ctx}
            access={access}
            domainFqn={session.currentDomain?.fqn ?? null}
          />
        );
      }),
    );
  }
  if (personas)
    remove.push(
      registerSettingsSection(
        "personas",
        deferred(async () => (await personas()).PersonasAdapter),
      ),
    );
  if (assets)
    remove.push(
      registerSettingsSection(
        "assets",
        assetAdapter(
          deferred(async () => (await assets()).assetsSection.component),
        ),
      ),
    );
  if (properties) {
    remove.push(
      registerSettingsSection(
        "properties",
        deferred(async () => (await properties()).CustomPropertiesSection),
      ),
    );
    remove.push(
      registerProfileExtension(
        deferred(
          async () => (await properties()).MyCustomPropertyValuesSection,
        ),
      ),
    );
  }
  return () =>
    remove
      .splice(0)
      .reverse()
      .forEach((dispose) => dispose());
}
