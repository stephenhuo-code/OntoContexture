import { useFollow, FollowNotice, type FollowPort } from "./TableFollow";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@contexture/ui";
import { TYPE_LABEL } from "../assets/labels";
import { AssetBrowser } from "./AssetBrowser";
import {
  denied,
  failure,
  followApi,
  stats,
  type Search,
  type Stats,
} from "./api";
import { scopeKey, requestSlot, type MyDataScope } from "./scope";
import "./my-data.css";

type Resume = Omit<Search, "page" | "priorPrefix">;
export interface MyDataPanelProps {
  scope: MyDataScope;
  signal: AbortSignal;
  restored?: Resume;
  followPort?: FollowPort;
  pickDomain: () => Promise<string | null | undefined>;
  applyDomain: (domain: string | null, resume: Resume) => Promise<void>;
}

const titles = { total: "拥有的资产", table: "表", database: "数据库" };
function Counts({
  signal,
  revoke,
}: {
  signal: AbortSignal;
  revoke: () => void;
}) {
  const [data, setData] = useState<Stats>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const slot = requestSlot(signal);
    const current = slot.next();
    setError("");
    stats(current)
      .then((value) => {
        if (!current.aborted) setData(value);
      })
      .catch((err) => {
        if (current.aborted) return;
        if (denied(err)) revoke();
        else setError(failure(err));
      });
    return () => slot.cancel();
  }, [signal, revoke, retry]);
  return (
    <>
      <div className="md-counts">
        {(Object.keys(titles) as (keyof Stats)[]).map((k) => (
          <div key={k}>
            {titles[k]}
            <strong>{data?.[k] ?? "—"}</strong>
          </div>
        ))}
      </div>
      {(error || (data && Object.values(data).includes(null))) && (
        <div role="status">
          {error || "拥有统计暂时无法核实"}{" "}
          <Button variant="ghost" onClick={() => setRetry((n) => n + 1)}>
            重试统计
          </Button>
        </div>
      )}
    </>
  );
}

function Panel({
  scope,
  signal: hostSignal,
  restored,
  followPort,
  pickDomain,
  applyDomain,
}: MyDataPanelProps) {
  const [selection, setSelection] = useState<Resume>(
    restored ?? { tab: "owned" },
  );
  const [access] = useState(() => new AbortController());
  const signal = useMemo(
    () => AbortSignal.any([hostSignal, access.signal]),
    [hostSignal, access],
  );
  const [revoked, setRevoked] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [problem, setProblem] = useState("");
  const preferred = useRef<string | undefined>(undefined);
  const reset = (tab: Resume["tab"]) => {
    preferred.current = undefined;
    setSelection({ tab });
  };
  const revoke = useCallback(() => {
    access.abort();
    setRevoked(true);
  }, [access]);
  const follow = useFollow(followPort, signal, revoke);
  const keyword = selection.keyword?.trim() ?? "";
  const type = selection.type,
    tab = selection.tab;
  const filters = useMemo(
    () => ({ tab, ...(type ? { type } : {}), ...(keyword ? { keyword } : {}) }),
    [keyword, type, tab],
  );
  useEffect(() => {
    hostSignal.addEventListener("abort", revoke);
    return () => hostSignal.removeEventListener("abort", revoke);
  }, [hostSignal, revoke]);
  if (signal.aborted || revoked) return <p role="alert">无权查看当前内容</p>;
  async function selectDomain() {
    setSwitching(true);
    setProblem("");
    try {
      const selected = await pickDomain();
      if (!signal.aborted && selected !== undefined)
        await applyDomain(selected, filters);
    } catch (err) {
      if (!signal.aborted)
        setProblem(err instanceof Error ? err.message : "领域切换失败，请重试");
    } finally {
      if (!signal.aborted) setSwitching(false);
    }
  }
  return (
    <section className="md-panel" aria-label="我的数据与关注">
      <header>
        <h2>{tab === "owned" ? "我的数据" : "我的关注"}</h2>
        <Button
          variant="secondary"
          busy={switching}
          onClick={() => void selectDomain()}
        >
          {scope.domain || "全部领域"}
        </Button>
      </header>
      {problem && <p role="alert">{problem}</p>}
      <div role="tablist" aria-label="资产范围">
        {(["owned", "following"] as const).map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            onClick={() => {
              if (tab !== t) reset(t);
            }}
          >
            {t === "owned" ? "我的数据" : "关注"}
          </button>
        ))}
      </div>
      {scope.domain && type === "tag" && (
        <p role="status">
          单独搜索分类标签不限定领域，拥有统计仍按全部类型计算。
        </p>
      )}
      {tab === "owned" && <Counts signal={signal} revoke={revoke} />}
      <div className="md-tools">
        <input
          aria-label="搜索资产"
          type="search"
          placeholder="搜索资产"
          value={selection.keyword ?? ""}
          onChange={(event) => {
            if (Array.from(event.target.value.trim()).length > 200)
              preferred.current = undefined;
            setSelection({ ...selection, keyword: event.target.value });
          }}
        />
        <select
          aria-label="资产类型"
          value={type ?? ""}
          onChange={(event) =>
            setSelection({
              ...selection,
              type: (event.target.value || undefined) as Search["type"],
            })
          }
        >
          <option value="">全部类型</option>
          {Object.entries(TYPE_LABEL).map(([id, label]) => (
            <option value={id} key={id}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <FollowNotice state={follow} />
      {Array.from(keyword).length > 200 ? (
        <p role="alert">关键词最多 200 个字符</p>
      ) : (
        <AssetBrowser
          key={JSON.stringify(filters)}
          preferred={preferred}
          filters={filters}
          follow={follow}
          signal={signal}
          revoke={revoke}
          clear={() => reset(tab)}
        />
      )}
    </section>
  );
}

export function MyDataPanel(props: MyDataPanelProps) {
  const port = Object.hasOwn(props, "followPort")
    ? props.followPort
    : followApi;
  return (
    <Panel
      key={JSON.stringify([scopeKey(props.scope), !!port])}
      {...props}
      followPort={port}
    />
  );
}
