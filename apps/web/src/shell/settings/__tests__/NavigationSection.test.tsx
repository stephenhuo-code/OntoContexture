import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { QE, DEFAULT_NAV } from "../../../__tests__/shell-fixtures";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
async function setup(
  read:
    | "initial"
    | "fallback"
    | "mismatch"
    | "timeout"
    | "denied"
    | "pending"
    | "writeDenied",
) {
  history.replaceState(null, "", "#navigation");
  const path = "/bff/v1/shell/navigation/" + QE.id;
  let count = 0;
  const calls = stubShellApi(
    { isAdmin: true },
    {
      "GET /bff/v1/settings/access": () => ({
        body: { personal: "denied", navigation: "visible" },
      }),
      "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE] } }),
      ["GET " + path]: () => {
        if (++count === 1 && read !== "initial")
          return { body: { ...DEFAULT_NAV, raw: [] } };
        if (read === "timeout" || read === "denied")
          return {
            status: read === "timeout" ? 502 : 403,
            body: { code: "upstream.rejected", message: "未能读取" },
          };
        if (read === "mismatch")
          return { body: { ...DEFAULT_NAV, source: "persona", raw: [] } };
        return { body: { ...DEFAULT_NAV, source: "fallback_error", raw: [] } };
      },
      ["PUT " + path]: () =>
        read === "writeDenied"
          ? { status: 403, body: { code: "authz.denied", message: "拒绝写入" } }
          : {
              body: {
                outcome: {
                  status: read === "pending" ? "pending_approval" : "completed",
                },
                navigation: DEFAULT_NAV,
              },
            },
    },
  );
  await openShell();
  return {
    calls,
    path,
    dialog: within(await screen.findByRole("dialog", { name: "设置" })),
  };
}
it("初次读取返回回退状态不提供盲写", async () => {
  const { dialog } = await setup("initial");
  expect(await dialog.findByRole("alert")).toHaveTextContent(/无法读取/);
  expect(dialog.queryByRole("button", { name: "保存" })).toBeNull();
});
it.each([
  "fallback",
  "mismatch",
  "timeout",
  "denied",
  "pending",
  "writeDenied",
] as const)("保存后 %s 不更新外壳", async (read) => {
  const { calls, path, dialog } = await setup(read);
  await userEvent.click(
    await dialog.findByRole("button", { name: "下移 首页" }),
  );
  await userEvent.click(dialog.getByRole("button", { name: "保存" }));
  if (read === "pending") await screen.findByText(/等待审批/);
  else if (read === "writeDenied") {
    await dialog.findByRole("alert");
    expect(dialog.queryByRole("button", { name: "保存" })).toBeNull();
  } else await dialog.findByText(/未确认/);
  expect(screen.queryByText(/^已保存/)).toBeNull();
  expect(
    calls.filter((c) => c.method === "GET" && c.path === path),
  ).toHaveLength(read === "pending" || read === "writeDenied" ? 1 : 2);
  expect(calls.some((c) => c.path.includes("/settings/profile"))).toBe(false);
});
