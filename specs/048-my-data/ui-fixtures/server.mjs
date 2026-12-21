// 048 离线对照。当前 Web 源码在内存中构建，不使用已有 dist 或开发代理。
import { createServer } from "node:http";
import { shellSession } from "../../../apps/web/src/__tests__/shell-fixtures.ts";
import { build } from "../../../apps/web/node_modules/vite/dist/node/index.js";

const built = await build({
  root: "apps/web",
  configLoader: "runner",
  envDir: false,
  build: { write: false, reportCompressedSize: false },
});
const files = new Map();
for (const bundle of [built].flat()) {
  for (const entry of bundle.output) {
    files.set("/" + entry.fileName, entry.code ?? entry.source);
  }
}

const session = shellSession({ loginInstance: "a".repeat(64) }, "离线演示");
const id = "00000000-0000-4000-8000-000000000048";
const fqn = "offline.public.stock";
const table = {
  asset: { entityType: "table", id, fqn },
  name: "仓库余量",
  follow: "unknown",
};
const column = {
  asset: {
    entityType: "tableColumn",
    id: fqn + ".quantity",
    fqn: fqn + ".quantity",
    parentTableId: id,
  },
  name: "结存数量",
  follow: "unsupported",
};
const mime = { html: "text/html", css: "text/css", js: "text/javascript" };
let partial = false;
let denied = false;
let empty = false;
let failed = false;
const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const path = url.pathname;
  res.setHeader("Cache-Control", "no-store");
  function json(value, status = 200) {
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(value));
  }
  if (req.method === "GET") {
    if (path === "/home") {
      // ui-parity 按顺序创建独立上下文，每次导航重新设置夹具。
      partial = url.searchParams.has("partial");
      denied = url.searchParams.has("denied");
      empty = url.searchParams.has("empty");
      failed = url.searchParams.has("failed");
    }
    const file = path === "/home" ? "/index.html" : path;
    if (files.has(file)) {
      res.setHeader("Content-Type", mime[file.split(".").at(-1)] ?? "application/octet-stream");
      return res.end(files.get(file));
    }
    if (path === "/bff/v1/me") return json(session.user);
    if (path === "/bff/v1/shell/session") return json(session);
    if (path === "/bff/v1/settings/access") return json({
      personal: "visible", assets: denied ? "denied" : "visible",
    });
    if (!denied && path === "/bff/v1/my-data/stats") {
      const total = partial ? null : empty ? 0 : 1;
      partial = false;
      return json({ total, table: empty ? 0 : 1, database: 0 });
    }
  }
  if (!denied && req.method === "POST" && ["/bff/v1/my-data/search", "/bff/v1/my-data/summary"].includes(path)) {
    let raw = "";
    for await (const chunk of req) raw += chunk;
    const body = JSON.parse(raw);
    if (path.endsWith("/search")) {
      if (failed) {
        failed = false;
        return json({ code: "mydata.read_failed", message: "读取失败" }, 502);
      }
      const items = empty || body.tab === "following" ? [] : [table, column].filter(
        item => (!body.type || item.asset.entityType === body.type) &&
          (!body.keyword || item.name.includes(body.keyword)));
      return json({ items, more:false, overflow:false, issues:[], pageState:"end" });
    }
    const item = [table,column].find(row => row.asset.id === body.asset?.id);
    if (item) return json({
      item, description:"离线对照用库存记录", domains:[], owners:[],
      unavailable:item === table ? ["follow"] : [], canChangeFollow:false,
    });
  }
  if (denied && path.startsWith("/bff/v1/my-data/") || !["GET","POST"].includes(req.method)) {
    console.error("拒绝非预期访问", req.method, path);
    return json({},403);
  }
  json({},404);
});
server.listen(48480,"127.0.0.1",()=>console.log("048 ready"));
