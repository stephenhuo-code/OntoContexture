// 领域选择器（FR-037、FR-038）：搜索、全部领域、可展开层级树；应用后写默认领域并整页重新加载
import type { DomainNode } from "@contexture/ts-api";
import { Button } from "@contexture/ui";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useLocation } from "react-router";
import { ApiFailure } from "../api";
import { zh } from "../i18n/zh-CN";
import { applyDomain, loadDomains } from "./api";
import { reloadWithoutPaging } from "./browser";
import { NavIcon } from "./icons";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell.domain;

/** 搜索时保留匹配项及其祖先 */
function filterTree(nodes: DomainNode[], q: string): DomainNode[] {
  if (!q) return nodes;
  return nodes.flatMap((n) => {
    const kids = filterTree(n.children ?? [], q);
    return n.name.includes(q) || n.fqn.includes(q) || kids.length
      ? [{ ...n, children: kids }]
      : [];
  });
}

function errorText(error: unknown) {
  const e = error instanceof ApiFailure ? error.error : null;
  return e ? `${e.message}（${e.code}）` : zh.httpFailure;
}

export function DomainPicker({
  onClose,
  onSelect,
}: {
  onClose: () => void;
  onSelect?: (value: string | null) => void;
}) {
  const { session } = useShellSession();
  const location = useLocation();
  const current = session.currentDomain?.fqn ?? null;
  const [draft, setDraft] = useState<string | null>(current);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const domains = useQuery({
    queryKey: ["session", "shell", "domains", session.user.user_id],
    queryFn: ({ signal }) => loadDomains(signal),
    retry: false,
    gcTime: 0,
  });
  useEffect(() => {
    if (onSelect) return;
    const onKey = (e: KeyboardEvent) =>
      e.key === "Escape" && !saving && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose, saving, onSelect]);

  const q = query.trim();
  const apply = async () => {
    if (onSelect) {
      onSelect(draft);
      return;
    }
    setSaving(true);
    setFailure(null);
    try {
      await applyDomain(draft);
      reloadWithoutPaging(location);
    } catch (error) {
      setFailure(errorText(error));
      setSaving(false);
    }
  };

  const row = (
    fqn: string | null,
    label: string,
    depth: number,
    kids?: DomainNode[],
  ) => {
    const expanded = !!q || (fqn !== null && open[fqn]);
    return (
      <div key={fqn ?? ""}>
        <div
          role="treeitem"
          aria-label={label}
          aria-selected={draft === fqn}
          aria-expanded={kids?.length ? expanded : undefined}
          tabIndex={0}
          className={draft === fqn ? "tree-row is-selected" : "tree-row"}
          style={{ paddingLeft: 8 + depth * 20 }}
          onClick={() => setDraft(fqn)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              setDraft(fqn);
            }
          }}
        >
          {kids?.length ? (
            <button
              type="button"
              className="tree-twist"
              aria-label={expanded ? t.collapse(label) : t.expand(label)}
              onClick={(e) => {
                e.stopPropagation();
                if (fqn) setOpen({ ...open, [fqn]: !open[fqn] });
              }}
            >
              <NavIcon name="chevron" strokeWidth={1.5} />
            </button>
          ) : (
            <span className="tree-twist" aria-hidden="true" />
          )}
          <span className="ellipsis">{label}</span>
        </div>
        {kids?.length && expanded
          ? kids.map((k) => row(k.fqn, k.name, depth + 1, k.children))
          : null}
      </div>
    );
  };

  const dialog = (
    <div
      className={onSelect ? "account-shade" : "shell-scrim"}
      onClick={(e) => {
        if (onSelect && e.currentTarget === e.target) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="domain-picker-title"
        className="shell-modal"
      >
        <div className="shell-modal-head">
          <h2 id="domain-picker-title">{t.title}</h2>
          <button
            type="button"
            className="icon-button"
            aria-label={zh.shell.close}
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <div className="shell-modal-body">
          <input
            type="search"
            autoFocus={!!onSelect}
            className="ctx-input"
            aria-label={t.search}
            placeholder={t.search}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div role="tree" aria-label={t.title} className="domain-tree">
            {row(null, t.all, 0)}
            {domains.data &&
              filterTree(domains.data, q).map((d) =>
                row(d.fqn, d.name, 0, d.children),
              )}
          </div>
          {domains.isPending && <p className="shell-muted">{t.loading}</p>}
          {domains.data?.length === 0 && (
            <p className="shell-muted">{t.empty}</p>
          )}
          {domains.isError && <p role="alert">{errorText(domains.error)}</p>}
          {failure && <p role="alert">{failure}</p>}
        </div>
        <div className="shell-modal-foot">
          <span className="shell-muted">{t.hint}</span>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            {zh.shell.cancel}
          </Button>
          <Button
            onClick={() => void apply()}
            disabled={draft === current}
            busy={saving}
          >
            {t.apply}
          </Button>
        </div>
      </div>
    </div>
  );
  return onSelect ? dialog : createPortal(dialog, document.body);
}
