// 从工作树根运行。Vite 只在内存构建，不启动开发代理，不读取环境文件。
import { createServer } from "node:http";
import { build } from "../../../apps/web/node_modules/vite/dist/node/index.js";
import {
  shellSession,
  QE,
  SQE,
  DEFAULT_NAV,
} from "../../../apps/web/src/__tests__/shell-fixtures.ts";
const built = await build({
  root: "apps/web",
  configLoader: "runner",
  envFile: false,
  build: { write: false },
  logLevel: "error",
});
const files = new Map(
  [built]
    .flat()
    .flatMap((chunk) =>
      chunk.output.map((f) => [
        "/" + f.fileName,
        f.type === "chunk" ? f.code : f.source,
      ]),
    ),
);
const session = shellSession(
  {
    loginInstance: "a".repeat(64),
    isAdmin: true,
    personas: [QE, SQE],
    currentPersona: { state: "selected", persona: QE },
  },
  "离线管理员",
);
session.user.roles = ["admin"];
const team = {
  type: "team",
  id: "d232f855-cc09-47b1-a023-c0b09e8d1343",
  name: "离线测试组",
};
const role = { id: "r1", name: "质量审核员" };
const permissions = {
  membership: {
    status: "ready",
    teams: [team],
    directRoles: [],
    inheritedRoles: [role],
  },
  digest: {
    status: "ready",
    totalRoles: 1,
    totalPolicies: 1,
    totalRules: 2,
    teamCount: 1,
    effectiveOperations: ["ViewAll"],
    deniedOperations: ["Delete"],
    grants: [
      {
        source: "teamRole",
        role,
        teamPath: [team],
        policies: [
          {
            policy: { id: "p1", name: "离线审核策略" },
            ruleCount: 2,
            allowedOperations: ["ViewAll"],
            deniedOperations: ["Delete"],
          },
        ],
      },
    ],
  },
};
const data = {
  "/me": session.user,
  "/shell/session": session,
  "/shell/task-count": { open: 0 },
  "/settings/access": {
    personal: "visible",
    members: "visible",
    memberUsers: "visible",
    memberTeams: "visible",
    properties: "visible",
    assets: "visible",
    navigation: "visible",
    personas: "visible",
  },
  "/settings/profile": {
    core: {
      status: "ready",
      description: "仅供离线核对",
      preferredName: "离线首选名",
      contactEmail: "qa@example.invalid",
      canEditDescription: false,
    },
    affiliations: {
      status: "ready",
      teams: [team],
      domains: [{ name: "测试域", fqn: "qa" }],
    },
    personalDefault: { status: "ready", persona: QE },
  },
  "/custom-properties/me/values": { items: [] },
  "/settings/permissions": permissions,
  "/shell/personas": { personas: [QE, SQE] },
  ["/shell/navigation/" + QE.id]: { ...DEFAULT_NAV, raw: [] },
};
const server = createServer((req, res) => {
  const path = req.url.split("?")[0];
  if (req.method !== "GET") {
    res.writeHead(405).end();
    return;
  }
  if (path.startsWith("/bff/v1/")) {
    let result = data[path.slice(7)];
    const mode = req.headers.cookie;
    if (mode === "view=partial" && result === permissions)
      result = { ...permissions, digest: { status: "failed" } };
    if (mode === "view=member") {
      const user = {
        ...session.user,
        roles: ["ai-engineer"],
        display_name: "离线工程师",
      };
      if (result === session) result = { ...session, user, isAdmin: false };
      if (result === session.user) result = user;
      if (path.endsWith("/settings/access"))
        result = { ...result, navigation: "denied", personas: "denied" };
    }
    res
      .writeHead(result ? 200 : 404, {
        "content-type": "application/json",
        "cache-control": "no-store",
      })
      .end(JSON.stringify(result ?? { code: "test.unmatched" }));
    return;
  }
  if (path === "/home")
    res.setHeader(
      "Set-Cookie",
      "view=" +
        (req.url === "/home?partial"
          ? "partial"
          : req.url === "/home?member"
            ? "member"
            : "normal") +
        "; Path=/; SameSite=Strict",
    );
  const file = path === "/home" ? "/index.html" : path;
  if (!files.has(file)) {
    res.writeHead(404).end();
    return;
  }
  res
    .writeHead(200, {
      "content-type": file.endsWith(".js")
        ? "text/javascript"
        : file.endsWith(".css")
          ? "text/css"
          : "text/html; charset=utf-8",
    })
    .end(files.get(file));
});
server.listen(0, "127.0.0.1", () =>
  console.log("http://127.0.0.1:" + server.address().port),
);
