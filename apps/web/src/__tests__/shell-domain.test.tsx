// 042 US2：领域选择器与应用领域（FR-027、FR-037、FR-038）
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { browser } from "../shell/browser";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const DOMAINS = {
  domains: [
    {
      fqn: "质量",
      name: "质量域",
      children: [{ fqn: "质量.来料检验", name: "来料检验", children: [] }],
    },
    { fqn: "生产", name: "生产域", children: [] },
  ],
};

async function openPicker() {
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(screen.getByRole("menuitem", { name: /当前领域/ }));
  return screen.findByRole("dialog", { name: "选择当前领域" });
}

it("用户卡片显示当前领域，无领域时为“全部领域”", async () => {
  stubShellApi();
  const view = await openShell();
  expect(screen.getByLabelText(/当前账号：/)).toHaveTextContent("全部领域");
  view.unmount();
  stubShellApi({ currentDomain: { fqn: "质量", name: "质量域" } });
  await openShell();
  expect(screen.getByLabelText(/当前账号：/)).toHaveTextContent("质量域");
});

it("选择器：搜索框、全部领域、层级树、当前领域预选、未改变时应用不可用、说明文案", async () => {
  stubShellApi(
    { currentDomain: { fqn: "生产", name: "生产域" } },
    { "GET /bff/v1/shell/domains": () => ({ body: DOMAINS }) },
  );
  await openShell();
  const dialog = await openPicker();
  expect(
    within(dialog).getByRole("searchbox", { name: "搜索领域" }),
  ).toBeVisible();
  const tree = await within(dialog).findByRole("tree");
  expect(
    within(tree).getByRole("treeitem", { name: "全部领域（不按领域过滤）" }),
  ).toBeVisible();
  expect(
    within(tree).getByRole("treeitem", { name: "生产域" }),
  ).toHaveAttribute("aria-selected", "true");
  expect(
    within(tree).queryByRole("treeitem", { name: "来料检验" }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    within(tree).getByRole("button", { name: "展开 质量域" }),
  );
  expect(
    within(tree).getByRole("treeitem", { name: "来料检验" }),
  ).toBeVisible();
  expect(within(dialog).getByRole("button", { name: "应用" })).toBeDisabled();
  expect(dialog).toHaveTextContent(
    "应用后保存为你的默认领域，适用的列表和搜索将按该领域过滤，页面会重新加载",
  );
  await userEvent.type(
    within(dialog).getByRole("searchbox", { name: "搜索领域" }),
    "来料",
  );
  expect(
    within(tree)
      .getAllByRole("treeitem")
      .map((t) => t.getAttribute("aria-label")),
  ).toEqual(["全部领域（不按领域过滤）", "质量域", "来料检验"]);
});

it("应用成功后整页重新加载当前地址，并写入所选领域", async () => {
  const replace = vi.spyOn(browser, "replace").mockImplementation(() => {});
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/shell/domains": () => ({ body: DOMAINS }),
      "PUT /bff/v1/shell/domain": () => ({
        body: { currentDomain: { fqn: "生产", name: "生产域" } },
      }),
    },
  );
  await openShell("/assets/sources/mock-mes?tab=tasks");
  const dialog = await openPicker();
  await userEvent.click(
    await within(dialog).findByRole("treeitem", { name: "生产域" }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "应用" }));
  await waitFor(() =>
    expect(replace).toHaveBeenCalledWith("/assets/sources/mock-mes?tab=tasks"),
  );
  expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
    domainFqn: "生产",
  });
});

it("选“全部领域”应用时写入 null", async () => {
  vi.spyOn(browser, "replace").mockImplementation(() => {});
  const calls = stubShellApi(
    { currentDomain: { fqn: "生产", name: "生产域" } },
    {
      "GET /bff/v1/shell/domains": () => ({ body: DOMAINS }),
      "PUT /bff/v1/shell/domain": () => ({ body: { currentDomain: null } }),
    },
  );
  await openShell();
  const dialog = await openPicker();
  await userEvent.click(
    await within(dialog).findByRole("treeitem", {
      name: "全部领域（不按领域过滤）",
    }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "应用" }));
  await waitFor(() =>
    expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
      domainFqn: null,
    }),
  );
});

it("应用失败：不重新加载，提示原因与错误码", async () => {
  const replace = vi.spyOn(browser, "replace").mockImplementation(() => {});
  stubShellApi(
    {},
    {
      "GET /bff/v1/shell/domains": () => ({ body: DOMAINS }),
      "PUT /bff/v1/shell/domain": () => ({
        status: 403,
        body: {
          code: "auth.om_forbidden",
          message: "没有修改默认领域的权限",
          trace_id: "t",
        },
      }),
    },
  );
  await openShell();
  const dialog = await openPicker();
  await userEvent.click(
    await within(dialog).findByRole("treeitem", { name: "生产域" }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "应用" }));
  expect(
    await within(dialog).findByText(/没有修改默认领域的权限/),
  ).toBeVisible();
  expect(within(dialog).getByText(/auth\.om_forbidden/)).toBeVisible();
  expect(replace).not.toHaveBeenCalled();
});

it.each([
  [{ body: { domains: [] } }, "暂无可选领域"],
  [
    {
      status: 502,
      body: {
        code: "upstream.unavailable",
        message: "OpenMetadata 不可用",
        trace_id: "t",
      },
    },
    "OpenMetadata 不可用",
  ],
])(
  "领域列表为空或失败时显示空状态或真实错误，全部领域仍可选",
  async (resp, text) => {
    stubShellApi(
      { currentDomain: { fqn: "生产", name: "生产域" } },
      { "GET /bff/v1/shell/domains": () => resp },
    );
    await openShell();
    const dialog = await openPicker();
    expect(await within(dialog).findByText(new RegExp(text))).toBeVisible();
    await userEvent.click(
      within(dialog).getByRole("treeitem", {
        name: "全部领域（不按领域过滤）",
      }),
    );
    expect(within(dialog).getByRole("button", { name: "应用" })).toBeEnabled();
  },
);
