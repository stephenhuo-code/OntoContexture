import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { URL } from "node:url";
import { directory, response } from "./data.mjs";
const data = directory();
createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const path = url.pathname;
  if (req.method === "GET") {
    if (Object.hasOwn(data, path)) {
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify(response(data, url)));
    }
    if (path === "/home" || /^\/static\/[\w.-]+\.(css|js)$/.test(path)) {
      res.setHeader(
        "Content-Type",
        path === "/home"
          ? "text/html"
          : path.endsWith(".js")
            ? "text/javascript"
            : "text/css",
      );
      return res.end(
        readFileSync(
          "apps/web/dist" + (path === "/home" ? "/index.html" : path),
        ),
      );
    }
  }
  res.writeHead(404).end();
}).listen(14047, "127.0.0.1");
