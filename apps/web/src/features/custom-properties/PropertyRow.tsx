import { StatusBadge } from "@contexture/ui";
import type { Definition } from "./read";
import "./properties.css";

export function PropertyRow({
  item,
  value,
}: {
  item: Definition;
  value?: string;
}) {
  const label = item.displayName?.trim() || item.name;
  const kind =
    item.fieldType === "string"
      ? "文本"
      : item.fieldType === "integer"
        ? "整数"
        : item.fieldType;
  return (
    <li className="cp-row">
      <span className="cp-symbol" aria-hidden="true">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
        >
          <rect x="3" y="4" width="18" height="16" rx="3" />
          <path d="M7 9h10M7 14h6" />
        </svg>
      </span>
      <div className="cp-detail">
        <strong>{label}</strong>
        {value !== undefined && <div className="cp-value">{value}</div>}
        <small>
          {[label !== item.name && item.name, item.description]
            .filter(Boolean)
            .join(" · ")}
        </small>
      </div>
      <StatusBadge>{kind} · 只读</StatusBadge>
    </li>
  );
}
