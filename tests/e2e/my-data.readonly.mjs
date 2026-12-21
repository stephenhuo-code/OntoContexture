/* global fetch, setTimeout */
import { URL } from "node:url";
// 仅限单独授权的两个演示账号。无存储、无请求日志，只输出有限枚举与状态。
import process, { env, argv } from "node:process";
import { log } from "node:console";
import { chromium } from "@playwright/test";
import { APP_ORIGIN, login } from "./helpers/login.ts";

const kinds =
  "table tableColumn storedProcedure databaseSchema database chart dashboard dashboardDataModel pipeline topic container directory file spreadsheet worksheet searchIndex mlmodel dataProduct metric glossaryTerm tag apiCollection apiEndpoint page".split(
    " ",
  );
if (
  argv[2] !== "--approved-read-only" ||
  APP_ORIGIN !== "https://ctx.stephenwebsite.net" ||
  env.DEBUG ||
  env.PWDEBUG
)
  throw Error("需单独核准只读窗口且禁止调试");
const prefix = "/bff/v1/";
const browser = await chromium.launch();
try {
  for (const user of ["engineer1", "admin1"]) {
    const context = await browser.newContext({
      locale: "zh-CN",
      serviceWorkers: "block",
    });
    const page = await context.newPage();
    let entered = false;
    try {
      await context.route("**/*", (route) => {
        const req = route.request(),
          u = new URL(req.url());
        if (["GET", "HEAD"].includes(req.method())) return route.continue();
        if (
          req.method() === "POST" &&
          ((u.origin === APP_ORIGIN &&
            [
              "auth/logout",
              "assets/search",
              "assets/type-counts",
              "my-data/search",
              "my-data/summary",
            ].some((p) => u.pathname === prefix + p)) ||
            (u.protocol === "https:" &&
              u.pathname.includes("/login-actions/authenticate")))
        )
          return route.continue();
        return route.abort();
      });
      const session = page
        .waitForResponse(
          (r) =>
            r.url() === APP_ORIGIN + "/bff/v1/shell/session" &&
            r.status() === 200,
        )
        .then(async (r) => {
          const s = await r.json();
          return {
            domain: s.currentDomain === null ? "all" : "scoped",
            persona: s.currentPersona?.persona
              ? "active"
              : s.currentPersona?.state === "none"
                ? "none"
                : "unselected",
          };
        })
        .catch(() => null);
      const me = await login(page, user, "/home", { persona: "keep" });
      entered = me.status() === 200;
      if (!entered) throw Error();
      log(user, await session);
      if (argv[3] === "--scope-only") continue;
      if (argv[3] === "--panel") {
        await page.setViewportSize({
          width: user === "engineer1" ? 1440 : 390,
          height: 900,
        });
        await page.getByLabel(/当前账号：/).click();
        await page
          .getByRole("menuitem", { name: "我的数据与关注", exact: true })
          .click();
        const panel = page.getByRole("region", { name: "我的数据与关注" });
        const summary = panel.getByRole("article");
        const counts = panel.locator(".md-counts strong");
        const visible = async () => {
          await summary.waitFor({ state: "visible", timeout: 20000 });
          if (
            await panel
              .getByRole("button", { name: /^(关注|取消关注)$/ })
              .count()
          )
            throw Error();
          if (!(await panel.evaluate((el) => el.scrollWidth <= el.clientWidth)))
            throw Error();
        };
        await visible();
        const before = await counts.allTextContents();
        log(
          user,
          "panel-summary",
          before.length === 3 && before.every((n) => /^\d+$/.test(n)),
        );
        await panel
          .getByRole("button", { name: "下一页", exact: true })
          .click();
        await panel
          .getByText("第 2 页", { exact: true })
          .waitFor({ timeout: 20000 });
        await visible();
        const same = await counts.allTextContents();
        if (before.join() !== same.join()) throw Error();
        log(user, "panel-next-ok");
        await panel.getByRole("tab", { name: "关注", exact: true }).click();
        await panel
          .getByText("暂无记录", { exact: true })
          .waitFor({ timeout: 20000 });
        if ((await summary.count()) || (await counts.count())) throw Error();
        log(user, "panel-empty-ok");
        continue;
      }
      const out = await page.evaluate(
        async ({ kinds, ownedOnly, relations }) => {
          const out = {};
          async function read(label, path, body) {
            await new Promise((resolve) => setTimeout(resolve, 550));
            const r = await fetch("/bff/v1/" + path, {
              method: body ? "POST" : "GET",
              ...(body
                ? {
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(body),
                  }
                : {}),
              cache: "no-store",
              redirect: "error",
            });
            out[label] = [r.status];
            if ([401, 429, 504].includes(r.status)) throw Error();
            if (!r.ok) {
              if (
                r.status === 503 &&
                (await r.json()).code === "mydata.unverified"
              )
                out[label].push("unverified");
              return;
            }
            return r.json();
          }
          const access = await read("access", "settings/access");
          if (access?.assets !== "visible") {
            out.access.push("not-visible");
            return out;
          }
          out.access.push("visible");
          const stats = await read("stats", "my-data/stats");
          if (stats)
            out.stats.push(
              ...["total", "table", "database"].map((k) =>
                stats[k] === null
                  ? "unknown"
                  : Number.isInteger(stats[k])
                    ? "integer"
                    : "invalid",
              ),
            );
          if (relations) {
            out.zeroDatabase = stats?.database === 0;
            for (const type of [undefined, "table"]) {
              const label = type ? "table" : "mixed";
              const result = await read(label, "my-data/search", {
                tab: "following",
                type,
                page: 1,
              });
              out[label + "Empty"] =
                result?.pageState === "end" &&
                result.overflow === false &&
                result.more === false &&
                result.items.length === 0 &&
                result.issues.length === (type ? 0 : 3) &&
                result.issues.every((issue) => issue.reason === "unsupported");
            }
            return out;
          }
          if (ownedOnly) {
            const keys = new Set(),
              tables = new Set(),
              checks = new Map();
            let priorPrefix,
              complete = false;
            for (let page = 1; page <= 8; page++) {
              const search = { tab: "owned", page, priorPrefix };
              const list = await read("mixed" + page, "my-data/search", search);
              if (
                !list ||
                !["next", "end"].includes(list.pageState) ||
                list.overflow !== false
              )
                break;
              for (const { asset } of list.items) {
                const kind = asset.entityType;
                if (!["table", "tableColumn"].includes(kind)) throw Error();
                const key = JSON.stringify([asset.parentTableId, asset.id]);
                if (keys.has(key)) throw Error();
                keys.add(key);
                if (kind === "table") tables.add(asset.id);
                if (!checks.has(kind)) checks.set(kind, { asset, search });
              }
              if (list.pageState === "end") {
                complete = list.more === false;
                break;
              }
              if (!list.prefix || list.items.length !== 25) break;
              priorPrefix = list.prefix;
            }
            out.complete =
              complete &&
              checks.size === 2 &&
              stats?.total === tables.size &&
              stats?.table === tables.size;
            if (!out.complete) return out;
            for (const [kind, selection] of checks) {
              const summary = await read(
                kind + "-summary",
                "my-data/summary",
                selection,
              );
              out[kind + "-match"] =
                summary?.canChangeFollow === false &&
                summary?.item?.asset?.id === selection.asset.id &&
                summary.item.asset.fqn === selection.asset.fqn &&
                summary.item.asset.parentTableId ===
                  selection.asset.parentTableId;
            }
            const list = await read("owned-table", "my-data/search", {
              tab: "owned",
              type: "table",
              page: 1,
            });
            out.sameTables =
              list?.pageState === "end" &&
              list.items.length === tables.size &&
              list.items.every((i) => tables.has(i.asset.id));
            return out;
          }
          const counts = await read("types", "assets/type-counts", {});
          const positive = kinds.filter((k) =>
            counts?.counts?.some((v) => v.entityType === k && v.count > 0),
          );
          out.types.push(...positive);
          for (const kind of positive.slice(0, 6)) {
            const label = "006-" + kind;
            const list = await read(label, "assets/search", {
              entityType: kind,
              page: 1,
              pageSize: 15,
            });
            if (!list) continue;
            const ref = list.hits?.[0]?.ref;
            out[label].push(
              ref?.entityType === kind ? "sample" : "no-sample",
              list.total ===
                counts.counts.find((v) => v.entityType === kind).count
                ? "consistent"
                : "different",
            );
            if (
              ref?.entityType !== kind ||
              !ref.fqn ||
              [".", ".."].includes(ref.fqn)
            )
              continue;
            const info = await read(
              label + "-summary",
              "assets/summary/" + kind + "/" + encodeURIComponent(ref.fqn),
            );
            if (info)
              out[label + "-summary"].push(
                info.ref?.entityType === kind &&
                  info.ref.fqn === ref.fqn &&
                  (kind === "tableColumn"
                    ? info.ref.id === ref.fqn &&
                      !!info.parentTable?.id &&
                      info.parentTable.id === list.hits[0].parentTable?.id &&
                      info.parentTable.fqn === list.hits[0].parentTable?.fqn
                    : info.ref.id === ref.id)
                  ? "matched"
                  : "different",
                (list.hits[0].governance?.owners || []).length > 0 &&
                  (info.governance?.owners || []).length ===
                    list.hits[0].governance.owners.length &&
                  info.governance.owners.every((owner) =>
                    list.hits[0].governance.owners.some(
                      (x) => x.type === owner.type && x.id === owner.id,
                    ),
                  )
                  ? "owners-match"
                  : "unconfirmed",
                Array.isArray(info.governance?.owners) &&
                  info.governance.owners.length > 0
                  ? "owner-present"
                  : "no-owner-evidence",
              );
          }
          for (const [tab, type] of [
            ["owned"],
            ["following"],
            ["owned", "database"],
            ["following", "glossaryTerm"],
            ["following", "tag"],
          ]) {
            const label = tab + "-" + (type || "mixed");
            const search = { tab, type, page: 1 };
            const list = await read(label, "my-data/search", search);
            if (!list) continue;
            out[label].push(
              ["next", "end"].includes(list.pageState)
                ? list.pageState
                : list.stopReason === "syncing"
                  ? "syncing"
                  : "interrupted",
              list.issues?.some((i) => i.reason === "unsupported")
                ? "unsupported"
                : list.items?.length
                  ? "sample"
                  : "no-sample",
            );
            if (list.items?.length)
              await read(label + "-summary", "my-data/summary", {
                asset: list.items[0].asset,
                search,
              });
          }
          return out;
        },
        {
          kinds,
          ownedOnly: argv[3] === "--owned",
          relations: argv[3] === "--relations",
        },
      );
      log(user, JSON.stringify(out));
      if (
        argv[3] === "--relations" &&
        !(out.zeroDatabase && out.tableEmpty && out.mixedEmpty)
      )
        process.exitCode = 1;
      if (
        argv[3] === "--owned" &&
        !(
          out.complete &&
          out.sameTables &&
          out["table-match"] &&
          out["tableColumn-match"]
        )
      )
        process.exitCode = 1;
    } catch {
      log(user, "incomplete");
      process.exitCode = 1;
    } finally {
      if (entered || page.url().startsWith(APP_ORIGIN + "/")) {
        const ended = await page
          .evaluate(
            async () =>
              (
                await fetch("/bff/v1/auth/logout", {
                  method: "POST",
                  redirect: "error",
                  cache: "no-store",
                })
              ).status === 204,
          )
          .catch(() => false);
        log(user, ended ? "logout-ok" : "logout-unconfirmed");
        if (!ended) process.exitCode = 1;
      }
      await context.close();
    }
  }
} finally {
  await browser.close();
}
