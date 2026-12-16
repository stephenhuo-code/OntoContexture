// 上下文中心区块（FR-018、FR-024、FR-025）：快捷操作、最近查看、收藏、按标签分组的快速链接
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import {
  useModuleBlocks,
  type BlockLink,
  type QuickActionId,
} from "./integrations";
import type { ShellModule } from "./modules";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell.blocks;
const LIMIT = 4;
const QUICK: { id: QuickActionId; label: string; icon: string }[] = [
  { id: "upload", label: t.upload, icon: "upload" },
  { id: "article", label: t.article, icon: "plus" },
  { id: "link", label: t.link, icon: "link" },
];

function Block({
  title,
  id,
  children,
}: {
  title: string;
  id: string;
  children: React.ReactNode;
}) {
  return (
    <section role="group" aria-labelledby={id} className="sub-block">
      <h3 id={id} className="sub-sec">
        {title}
      </h3>
      {children}
    </section>
  );
}

/** 每个区块默认最多 4 项，超过才提供“查看更多 / 收起”，各区块独立 */
function LinkList({ links }: { links: BlockLink[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? links : links.slice(0, LIMIT);
  return (
    <>
      <ul className="shell-list">
        {shown.map((l) => (
          <li key={l.id}>
            <Link to={l.to} className="shell-item">
              <NavIcon name="doc" strokeWidth={1.5} />
              <span className="ellipsis">{l.label}</span>
            </Link>
          </li>
        ))}
      </ul>
      {links.length > LIMIT && (
        <button
          type="button"
          className="sub-toggle"
          onClick={() => setAll(!all)}
        >
          {all ? t.less : t.more}
        </button>
      )}
    </>
  );
}

function useBlockQuery<T>(
  moduleId: string,
  kind: string,
  load: ((signal: AbortSignal) => Promise<T>) | undefined,
) {
  const { session } = useShellSession();
  return useQuery({
    queryKey: [
      "session",
      "shell",
      "block",
      moduleId,
      kind,
      session.currentDomain?.fqn ?? null,
    ],
    queryFn: ({ signal }) => load!(signal),
    enabled: !!load,
    retry: false,
    gcTime: 0,
  });
}

function LoadedLinks({
  moduleId,
  kind,
  title,
  load,
}: {
  moduleId: string;
  kind: string;
  title: string;
  load?: (signal: AbortSignal) => Promise<BlockLink[]>;
}) {
  const query = useBlockQuery(moduleId, kind, load);
  return (
    <Block title={title} id={`sub-block-${kind}`}>
      {!load ? (
        <p className="sub-note">{t.notOpen}</p>
      ) : query.isError ? (
        <p className="sub-note">{t.failed}</p>
      ) : (
        query.data && <LinkList links={query.data} />
      )}
    </Block>
  );
}

export function ModuleBlocksView({ module }: { module: ShellModule }) {
  const blocks = useModuleBlocks(module.id);
  const { notify } = useShellSession();
  const groups = useBlockQuery(module.id, "links", blocks?.linkGroups);
  return (
    <div className="sub-blocks">
      <Block title={t.quick} id="sub-block-quick">
        <div className="sub-actions">
          {QUICK.map((q) => {
            const run = blocks?.quickActions?.[q.id];
            return (
              <button
                key={q.id}
                type="button"
                className={run ? "shell-item" : "shell-item is-not-open"}
                onClick={() => (run ? run() : notify(t.actionNotOpen(q.label)))}
              >
                <NavIcon name={q.icon} strokeWidth={1.5} />
                <span className="ellipsis">{q.label}</span>
                {!run && (
                  <span className="not-open-tag">{zh.shell.notOpenTag}</span>
                )}
              </button>
            );
          })}
        </div>
      </Block>
      <LoadedLinks
        moduleId={module.id}
        kind="recent"
        title={t.recent}
        load={blocks?.recent}
      />
      <LoadedLinks
        moduleId={module.id}
        kind="favorites"
        title={t.favorites}
        load={blocks?.favorites}
      />
      {groups.data
        ?.filter((g) => g.links.length > 0)
        .map((g, i) => (
          <Block key={g.tag} title={g.tag} id={`sub-block-tag-${i}`}>
            <LinkList links={g.links} />
          </Block>
        ))}
    </div>
  );
}
