// 导航与目录图标（内联 SVG，线性风格；2026-11-08 负责人按附图调整）
// 042：外壳图标为织境自绘的 1.5px 细线条（FR-005、FR-006），不复制 OM 图标
const ICONS: Record<string, string[]> = {
  new: [
    "M7 3h10a4 4 0 0 1 4 4v10a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4Z",
    "M12 8v8",
    "M8 12h8",
  ],
  home: ["M3 10.5 12 3l9 7.5", "M5 9.5V20h5v-6h4v6h5V9.5"],
  assets: [
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Z",
    "M4 6v12c0 1.7 3.6 3 8 3",
    "M20 6v5",
    "M4 12c0 1.7 3.6 3 8 3",
    "M17.5 20.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
    "m19.7 19.7 1.8 1.8",
  ],
  agents: [
    "M10 3l1.6 4.4L16 9l-4.4 1.6L10 15l-1.6-4.4L4 9l4.4-1.6Z",
    "M18 14l.8 2.2L21 17l-2.2.8L18 20l-.8-2.2L15 17l2.2-.8Z",
    "M18 3v3M16.5 4.5h3",
  ],
  search: ["M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15Z", "m16 16 5 5"],
  database: [
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Z",
    "M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6",
    "M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  ],
  schema: ["m12 3 9 5-9 5-9-5Z", "m3 13 9 5 9-5"],
  table: [
    "M5 4h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Z",
    "M4 10h16",
    "M10 4v16",
  ],
  chevron: ["m9 6 6 6-6 6"],
  // 品牌：两条经线穿过两条纬线（织）
  brand: [
    "M9 4v16",
    "M15 4v16",
    "M3 9.5c3-2.6 6-2.6 9 0s6 2.6 9 0",
    "M3 14.5c3-2.6 6-2.6 9 0s6 2.6 9 0",
  ],
  overview: ["M4 4h7v7H4Z", "M13 4h7v4h-7Z", "M13 10h7v10h-7Z", "M4 13h7v7H4Z"],
  approval: [
    "M9 11l2 2 4-4",
    "M5 4h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Z",
  ],
  "module-asset": [
    "M5 4h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Z",
    "M17 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
    "M7 20a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
    "M15 14h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1Z",
  ],
  // ---------- 042 外壳 ----------
  explore: ["M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15Z", "m16 16 5 5"],
  connections: ["M7 7h4v4H7Z", "M13 13h4v4h-4Z", "M11 9h4v4", "M3 9h4M17 15h4"],
  govern: [
    "M12 3 4 6v6c0 4.5 3.4 7.8 8 9 4.6-1.2 8-4.5 8-9V6Z",
    "m9 12 2 2 4-4",
  ],
  "context-center": ["M4 5h16v11H8l-4 4Z", "M8 9h8", "M8 12h5"],
  glossary: ["M6 3h11a1 1 0 0 1 1 1v17l-6.5-3L5 21V4a1 1 0 0 1 1-1Z"],
  ontology: [
    "M12 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
    "M5 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
    "M19 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
    "m11 7-5 10M13 7l5 10M7 19h10",
  ],
  tags: ["M3 12V4h8l10 10-8 8Z", "M7.5 8.5h.01"],
  metrics: ["M4 20V10", "M10 20V4", "M16 20v-7", "M3 20h18"],
  workflows: ["M4 4h6v6H4Z", "M14 14h6v6h-6Z", "M7 10v4a3 3 0 0 0 3 3h4"],
  dashboard: [
    "M4 4h7v7H4Z",
    "M13 4h7v4h-7Z",
    "M13 10h7v10h-7Z",
    "M4 13h7v7H4Z",
  ],
  "ai-context": [
    "M12 3 13.8 8.2 19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8Z",
    "M18 17v4M16 19h4",
  ],
  articles: ["M6 3h12v18H6Z", "M9 7h6M9 11h6M9 15h4"],
  documents: ["M3 6h6l2 2h10v11H3Z"],
  memories: [
    "M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3Z",
    "M10 19h4M10.5 21h3",
  ],
  archive: ["M3 4h18v5H3Z", "M5 9v11h14V9", "M10 13h4"],
  chat: ["M4 5h16v11H9l-5 4Z"],
  more: ["M5 12h.01", "M12 12h.01", "M19 12h.01"],
  check: ["m5 12 5 5 9-10"],
  globe: [
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    "M3 12h18",
    "M12 3c2.5 2.7 2.5 15.3 0 18M12 3c-2.5 2.7-2.5 15.3 0 18",
  ],
  user: [
    "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z",
    "M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  ],
  gear: [
    "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
    "M19 12h2M3 12h2M12 3v2M12 19v2M17 7l1.5-1.5M5.5 18.5 7 17M17 17l1.5 1.5M5.5 5.5 7 7",
  ],
  logout: ["M15 4h4v16h-4", "M10 8l-4 4 4 4", "M6 12h10"],
  inbox: ["M4 13 6.5 5h11L20 13v6H4Z", "M4 13h5l1 2h4l1-2h5"],
  "panel-left": ["M4 4h16v16H4Z", "M9 4v16", "m15 9-3 3 3 3"],
  "panel-right": ["M4 4h16v16H4Z", "M9 4v16", "m13 9 3 3-3 3"],
};

export function NavIcon({
  name,
  className,
  strokeWidth = 1.7,
}: {
  name: string;
  className?: string;
  /** 042 外壳图标为 1.5px 细线条 */
  strokeWidth?: number;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      data-icon={name}
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {(ICONS[name] ?? []).map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}
