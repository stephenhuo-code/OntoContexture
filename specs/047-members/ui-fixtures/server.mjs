import { createServer } from "node:http";
import { readdirSync, readFileSync } from "node:fs";
import { URL } from "node:url";
import { directory, response, root } from "./data.mjs";
const data = directory();
const failurePath =
  root +
  "/users/" +
  data[root + "/users"].items.find((row) => row.isAdmin).user.id;
// 并行重建会清空 dist。每轮采集固定为服务启动时的同一份本地构建。
const dist = "apps/web/dist";
const files = new Map([["/home", readFileSync(dist + "/index.html")]]);
for (const file of readdirSync(dist + "/static")) {
  if (/^[\w.-]+\.(css|js)$/.test(file)) {
    files.set("/static/" + file, readFileSync(dist + "/static/" + file));
  }
}
createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const path = url.pathname;
  if (req.method === "GET") {
    if (Object.hasOwn(data, path)) {
      res.setHeader("Content-Type", "application/json");
      const body = response(data, url);
      if (
        path === failurePath &&
        req.headers.cookie?.split("; ").includes("scenario=role-error")
      ) {
        return res.end(
          JSON.stringify({ ...body, roles: { state: "unavailable" } }),
        );
      }
      return res.end(JSON.stringify(body));
    }
    if (files.has(path)) {
      if (path === "/home") {
        const scenario =
          url.searchParams.get("scenario") === "role-error"
            ? "role-error"
            : "normal";
        res.setHeader(
          "Set-Cookie",
          "scenario=" + scenario + "; Path=/bff; SameSite=Strict; HttpOnly",
        );
      }
      res.setHeader(
        "Content-Type",
        path === "/home"
          ? "text/html"
          : path.endsWith(".js")
            ? "text/javascript"
            : "text/css",
      );
      return res.end(files.get(path));
    }
  }
  res.writeHead(404).end();
}).listen(14047, "127.0.0.1");
