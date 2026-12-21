import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { URL } from "node:url";
import { fixtures } from "./data.mjs";
const data = fixtures(true, true);
createServer((req, res) => {
  const path = new URL(req.url, "http://127.0.0.1").pathname;
  if (req.method === "GET") {
    if (Object.hasOwn(data, path)) {
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify(data[path]));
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
