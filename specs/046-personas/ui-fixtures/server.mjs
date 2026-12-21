// From the 046 checkout, build the actual Web entry in memory. No proxy or writes.
import { createServer } from "node:http";
import { URL } from "node:url";
import console from "node:console";
import { build } from "../../../apps/web/node_modules/vite/dist/node/index.js";
import { shellSession } from "../../../apps/web/src/__tests__/shell-fixtures.ts";

const output = await build({
  root: "apps/web",
  configLoader: "runner",
  logLevel: "error",
  build: { write: false },
});
const files = new Map(output.output.map((item) => ["/" + item.fileName, item]));
const session = shellSession(
  { isAdmin: true, loginInstance: "a".repeat(64) },
  "离线审阅",
);
const access = {
  personal: "visible",
  personas: "visible",
  navigation: "visible",
  members: "visible",
  memberUsers: "visible",
  memberTeams: "denied",
};
const root = "/bff/v1/personas";
const user = {
  type: "user",
  id: "00000000-0000-4000-8000-000000000003",
  name: "offline-user",
};
const rows = ["设备巡检", "能源分析"].map((displayName, i) => ({
  id: "00000000-0000-4000-8000-00000000000" + (i + 1),
  type: "persona",
  name: i ? "energy" : "inspection",
  displayName,
  description: i ? "核对能耗记录" : "检查设备运行状态",
  systemDefault: i === 1,
  nameCollision: false,
  directCount: 1,
}));
const host = "127.0.0.1",
  port = 18446;
const server = createServer((req, res) => {
  const json = (value, status = 200) => {
    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
    });
    res.end(JSON.stringify(value));
  };
  if (req.method !== "GET" || req.headers.host !== host + ":" + port)
    return json({}, 403);
  const { pathname: path, searchParams } = new URL(req.url, "http://" + host);
  const file = files.get(path === "/home" ? "/index.html" : path);
  if (file) {
    res.setHeader(
      "Content-Type",
      file.fileName.endsWith(".js")
        ? "text/javascript"
        : file.fileName.endsWith(".css")
          ? "text/css"
          : "text/html; charset=utf-8",
    );
    return res.end(file.type === "chunk" ? file.code : file.source);
  }
  if (path === "/bff/v1/me") return json(session.user);
  if (path === "/bff/v1/shell/session") return json(session);
  if (path === "/bff/v1/settings/access") return json(access);
  if (path === root) {
    const q = (searchParams.get("q") ?? "").trim().toLowerCase();
    return json({
      items: rows.filter((row) =>
        [row.name, row.description, row.displayName].some((s) =>
          s.toLowerCase().includes(q),
        ),
      ),
      canCreate: false,
      canCreateWithMembers: false,
    });
  }
  if (path === root + "/system-default")
    return json({
      current: {
        id: rows[1].id,
        type: "persona",
        name: rows[1].name,
        displayName: rows[1].displayName,
        nameCollision: false,
      },
      canChange: false,
    });
  const row = rows.find((r) => path === root + "/" + r.id);
  if (row)
    return json({
      ...row,
      directMembers: [user],
      canEdit: false,
      canManageMembers: false,
    });
  return json({ code: "fixture.unmatched" }, 404);
});
server.listen(port, host, () => console.log("046 http://" + host + ":" + port));
