import { screen, fireEvent, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";
import { browser } from "../../shell/browser";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  history.replaceState(null, "", "/");
});
const loginInstance = "a".repeat(64);
function host(domain = false, allowed = true) {
  return stubShellApi(
    {
      loginInstance,
      currentDomain: domain ? { name: "新域", fqn: "new" } : null,
    },
    {
      "GET /bff/v1/settings/access": () => ({
        body: { personal: "visible", assets: allowed ? "visible" : "denied" },
      }),
      "GET /bff/v1/shell/domains": () => ({
        body: { domains: [{ name: "新域", fqn: "new" }] },
      }),
      "PUT /bff/v1/shell/domain": () => ({
        body: { currentDomain: { name: "新域", fqn: "new" } },
      }),
      "GET /bff/v1/my-data/stats": () => ({
        body: { total: null, table: null, database: null },
      }),
      "POST /bff/v1/my-data/search": () => ({
        body: {
          items: [],
          issues: [],
          pageState: "end",
          more: false,
          overflow: false,
        },
      }),
    },
  );
}
it.each([true, false])(
  "真实045宿主切域后按最新权限恢复关注首页 %s",
  async (allowed) => {
    const reload = vi.spyOn(browser, "replace").mockImplementation(() => {});
    history.replaceState(null, "", "/home#assets");
    const calls = host();
    const shell = await openShell();
    const panel = within(
      await screen.findByRole("region", { name: "我的数据与关注" }),
    );
    fireEvent.click(panel.getByRole("tab", { name: "关注" }));
    fireEvent.change(panel.getByRole("searchbox"), {
      target: { value: "订单" },
    });
    fireEvent.change(panel.getByRole("combobox"), {
      target: { value: "table" },
    });
    const select = panel.getByRole("button", { name: "全部领域" });
    await userEvent.click(select);
    await screen.findByText("新域");
    await userEvent.keyboard("{Escape}");
    expect(calls.filter((c) => c.method === "PUT")).toHaveLength(0);
    await userEvent.click(select);
    await userEvent.click(await screen.findByText("新域"));
    await userEvent.click(screen.getByRole("button", { name: "应用" }));
    await waitFor(() => expect(reload).toHaveBeenCalled());
    shell.unmount();
    history.replaceState(null, "", "/home");
    const next = host(true, allowed);
    await openShell();
    if (allowed) {
      await screen.findByDisplayValue("订单");
      await waitFor(() =>
        expect(
          next
            .filter((c) => c.path.endsWith("/my-data/search"))
            .map((c) => c.body),
        ).toEqual([
          { tab: "following", type: "table", keyword: "订单", page: 1 },
        ]),
      );
    } else {
      await waitFor(() =>
        expect(next.some((c) => c.path.endsWith("/settings/access"))).toBe(
          true,
        ),
      );
      expect(screen.queryByDisplayValue("订单")).toBeNull();
      expect(next.some((c) => c.path.includes("/my-data/"))).toBe(false);
    }
    expect(sessionStorage.getItem("settings.assetResume")).toBeNull();
  },
);
