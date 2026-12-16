// 042 模块声明（FR-010、FR-011、FR-017、FR-018、FR-020；data-model 3.7）
// “标识”存入 OM 侧栏定制文档，须与 OM 一致（research R1）；“路径”是织境路由。二者不得混用。
import { zh } from "../i18n/zh-CN";

export type Availability = "open" | "not_open";

export interface SubItem {
  /** OM subNav 标识 */
  id: string;
  label: string;
  icon: string;
  /** 织境路径 */
  path: string;
  availability: Availability;
  /** 计数徽标（FR-019），由接入特性提供，042 不取数 */
  countKey?: string;
  /** 二级项所需权限（FR-023），首版均不声明 */
  requiredPermission?: string;
}

export interface ShellModule {
  /** OM 模块标识 */
  id: string;
  label: string;
  icon: string;
  /** 点击一级项进入的默认入口 */
  entry: string;
  subItems?: readonly SubItem[];
}

const t = zh.shell;

export const MODULES: readonly ShellModule[] = [
  { id: "home", label: t.modules.home, icon: "home", entry: "/home" },
  {
    id: "explore",
    label: t.modules.explore,
    icon: "explore",
    entry: "/assets",
  },
  {
    id: "connections",
    label: t.modules.connections,
    icon: "connections",
    entry: "/assets/sources",
  },
  {
    id: "govern",
    label: t.modules.govern,
    icon: "govern",
    entry: "/governance",
    subItems: [
      { id: "glossary", path: "/governance/glossary", icon: "glossary" },
      {
        id: "ontology-explorer",
        path: "/governance/ontology",
        icon: "ontology",
      },
      { id: "tags", path: "/governance/classifications", icon: "tags" },
      { id: "metrics", path: "/governance/metrics", icon: "metrics" },
      { id: "workflows", path: "/governance/workflows", icon: "workflows" },
    ].map((s) => ({ ...s, label: t.sub[s.id], availability: "not_open" })),
  },
  {
    id: "context-center",
    label: t.modules.contextCenter,
    icon: "context-center",
    entry: "/context-center",
    subItems: [
      { id: "dashboard", path: "/context-center/overview", icon: "dashboard" },
      {
        id: "ai-context",
        path: "/context-center/ai-context",
        icon: "ai-context",
      },
      {
        id: "articles",
        path: "/context-center/articles",
        icon: "articles",
        countKey: "articles",
      },
      {
        id: "documents",
        path: "/context-center/files",
        icon: "documents",
        countKey: "documents",
      },
      {
        id: "memories",
        path: "/context-center/memories",
        icon: "memories",
        countKey: "memories",
      },
      {
        id: "archive",
        path: "/context-center/archive",
        icon: "archive",
        countKey: "archive",
      },
    ].map((s) => ({ ...s, label: t.sub[s.id], availability: "not_open" })),
  },
];

export const moduleById = (id: string) => MODULES.find((m) => m.id === id);

/** 模块根路径重定向（FR-011） */
export const MODULE_ROOT_REDIRECTS: Record<string, string> = {
  "/governance": "/governance/glossary",
  "/context-center": "/context-center/overview",
};

const under = (path: string, prefix: string) =>
  path === prefix || path.startsWith(`${prefix}/`);

export interface RouteMatch {
  module: ShellModule | null;
  sub: SubItem | null;
  /** 个人空间（/inbox、/inbox/tasks） */
  inbox: boolean;
}

/** 按实际路径匹配最具体的已声明路由；连接优先于探索的通用详情，查询参数不改变归属（FR-011） */
export function matchRoute(pathname: string): RouteMatch {
  const path = pathname.replace(/\/+$/, "") || "/";
  const inbox = under(path, "/inbox");
  let id: string | null = null;
  if (path === "/home") id = "home";
  else if (under(path, "/assets/sources")) id = "connections";
  else if (under(path, "/assets")) id = "explore";
  else if (under(path, "/governance")) id = "govern";
  else if (under(path, "/context-center")) id = "context-center";
  const module = id ? (moduleById(id) ?? null) : null;
  const sub = module?.subItems?.find((s) => under(path, s.path)) ?? null;
  return { module, sub, inbox };
}

/** 开发示例页只在开发与测试构建中注册 */
export const uiExamplesEnabled =
  import.meta.env.DEV || import.meta.env.MODE === "test";
