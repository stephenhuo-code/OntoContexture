// 049 离线只读。使用当前工作树 Web 构建和测试会话，不启动 Vite 代理。
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { resolve } from "node:path";
import { URL } from "node:url";
import { shellSession } from "../../../apps/web/src/__tests__/shell-fixtures.ts";

const web = resolve("apps/web");
const { build } = createRequire(resolve(web, "package.json"))("vite");
const { output } = await build({
  root: web,
  configLoader: "runner",
  envFile: false,
  logLevel: "error",
  build: { write: false },
});
const files = new Map(
  output.map((f) => ["/" + f.fileName, f.code ?? f.source]),
);
const session = shellSession({ loginInstance: "a".repeat(64) }, "离线工程师");
const api = "/bff/v1/custom-properties/";
const definitions = [
  {
    name: "site",
    displayName: "驻点",
    description: "常驻办公地点",
    fieldType: "string",
    supported: true,
  },
  {
    name: "desk",
    displayName: "工位号",
    description: "办公区工位编号",
    fieldType: "integer",
    supported: true,
  },
  {
    name: "region." + "assignmentHistory".repeat(4),
    displayName: "区域",
    description: "较长的历史区域记录，用于核对窄屏换行和字段对应关系。",
    fieldType: "enum",
    supported: false,
  },
];
const catalog = (category, items) => ({
  typeRef: { type: "type", id: "00000000-0000-4000-8000-000000000049" },
  category,
  items,
  canCreate: false,
  canEdit: false,
  createTypes: [],
  unavailable: ["createProtection", "editProtection"],
});
const data = {
  "/bff/v1/me": session.user,
  "/bff/v1/shell/session": session,
  "/bff/v1/shell/task-count": { count: 0 },
  "/bff/v1/settings/access": { personal: "visible", properties: "visible" },
  "/bff/v1/settings/profile": {
    core: {
      status: "ready",
      description: "离线资料",
      preferredName: null,
      contactEmail: null,
      canEditDescription: false,
    },
    affiliations: { status: "ready", teams: [], domains: [] },
    personalDefault: { status: "ready", persona: null },
  },
  [api + "definitions/user"]: catalog("user", definitions),
  [api + "definitions/glossaryTerm"]: catalog("glossaryTerm", []),
  [api + "me/values"]: {
    unavailable: "editProtection",
    items: definitions.map((definition, i) => ({
      definition,
      editable: false,
      state: i === 1 ? "present" : "absent",
      ...(i === 1 ? { displayValue: "0" } : {}),
    })),
  },
};
const origin = "http://127.0.0.1:14049";
createServer((req, res) => {
  const url = new URL(req.url, origin);
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "GET" || url.origin !== origin)
    return res.writeHead(405).end();
  const path = url.pathname;
  if (path === "/home") {
    const mode = url.searchParams.get("mode");
    const scenario = ["empty", "denied", "retry", "slow"].includes(mode)
      ? mode
      : "normal";
    res.setHeader(
      "Set-Cookie",
      "case049=" + scenario + "; Path=/bff; HttpOnly; SameSite=Strict",
    );
    return res
      .writeHead(200, { "Content-Type": "text/html; charset=utf-8" })
      .end(files.get("/index.html"));
  }
  if (/^\/static\/[\w.-]+\.(js|css)$/.test(path) && files.has(path)) {
    return res
      .writeHead(200, {
        "Content-Type": path.endsWith(".js") ? "text/javascript" : "text/css",
      })
      .end(files.get(path));
  }
  const json = (code, body) =>
    res
      .writeHead(code, { "Content-Type": "application/json" })
      .end(JSON.stringify(body));
  const scenario = req.headers.cookie?.match(/\bcase049=(\w+)/)?.[1];
  if (
    path === api + "definitions/table" ||
    (scenario === "denied" && path === api + "me/values")
  )
    return json(403, { code: "auth.om_forbidden", message: "无权查看" });
  if (path === api + "me/values" && scenario === "empty")
    return json(200, { items: [], unavailable: "editProtection" });
  if (path === api + "definitions/user") {
    if (scenario === "retry") {
      res.setHeader(
        "Set-Cookie",
        "case049=normal; Path=/bff; HttpOnly; SameSite=Strict",
      );
      return json(503, {
        code: "upstream.unavailable",
        message: "暂时无法读取",
      });
    }
    if (scenario === "slow")
      return setTimeout(() => json(200, data[path]), 4000);
  }
  if (Object.hasOwn(data, path)) return json(200, data[path]);
  res.writeHead(404).end();
}).listen(14049, "127.0.0.1");
