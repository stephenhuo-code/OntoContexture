import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { URL } from "node:url";
import { fixtures, root } from "./data.mjs";
const data = fixtures(true, true);
const regular = {
  id: "00000000-0000-4000-8000-000000000005",
  type: "user",
  name: "offline-reader",
  displayName: "林澄",
};
const group = data[root + "/teams"].items[0].team;
data[root + "/users"].items.unshift({ user: regular, teams: [group] });
data[root + "/users/" + regular.id] = {
  user: regular,
  description: "负责数据质量核对与报表维护。",
  teams: { state: "ready", value: [group] },
  roles: {
    state: "ready",
    value: {
      direct: [
        {
          type: "role",
          id: "00000000-0000-4000-8000-000000000006",
          name: "报表维护",
        },
      ],
      inherited: [
        {
          type: "role",
          id: "00000000-0000-4000-8000-000000000007",
          name: "质量复核",
        },
      ],
    },
  },
  personas: { state: "ready", value: { direct: [], inherited: [] } },
};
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
