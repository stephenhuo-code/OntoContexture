import { App } from "../../../App";
import { MemoryRouter } from "react-router";
import { render } from "@testing-library/react";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, it, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
async function edit(status: number) {
  history.replaceState(null, "", "#profile");
  let version = "原文";
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description: version,
            preferredName: null,
            contactEmail: null,
            canEditDescription: true,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "failed" },
        },
      }),
      "PATCH /bff/v1/settings/profile/bio": () => {
        version = "他人更新";
        return {
          status,
          body:
            status === 200
              ? {
                  description: "不同的读回结果",
                  outcome: { status: "completed" },
                }
              : status === 202
                ? { outcome: { status: "pending_approval" } }
                : { code: "settings.failed" },
        };
      },
    },
  );
  await openShell();
  await userEvent.click(
    await screen.findByRole("button", { name: "编辑简介" }),
  );
  const dialog = within(screen.getByRole("dialog", { name: "编辑简介" }));
  const text = dialog.getByRole("textbox");
  await userEvent.clear(text);
  await userEvent.type(text, "  <b>{Enter}草稿  ");
  return { dialog, text, calls };
}
it.each([409, 403, 502, 202])(
  "写入 %s 保留草稿，冲突与撤权禁止重复保存",
  async (status) => {
    const { dialog, text, calls } = await edit(status);
    const save = dialog.getByRole("button", { name: "保存" });
    await userEvent.click(save);
    await dialog.findByText("重新读取");
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({
      originalDescription: "原文",
      description: "  <b>\n草稿  ",
    });
    expect(text).toHaveValue("  <b>\n草稿  ");
    if (status === 502) expect(save).toBeEnabled();
    else expect(save).toBeDisabled();
    if (status === 202)
      expect(dialog.getByRole("link")).toHaveAttribute("href", "/inbox/tasks");
    await userEvent.click(dialog.getByText("重新读取"));
    expect(await screen.findByText("他人更新")).toBeVisible();
  },
);
it.each(["关闭", "取消", "子遮罩", "Esc"])(
  "%s 取消输入且不关闭外层",
  async (how) => {
    const { dialog, calls } = await edit(409);
    if (how === "Esc") await userEvent.keyboard("{Escape}");
    else if (how === "子遮罩")
      await userEvent.click(
        screen.getByRole("dialog", { name: "编辑简介" }).parentElement!,
      );
    else await userEvent.click(dialog.getByRole("button", { name: how }));
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.getByText("原文")).toBeVisible();
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
  },
);
it("成功状态与读回不一致时明确未确认并保留多行原稿", async () => {
  const { dialog, text } = await edit(200);
  await userEvent.click(dialog.getByRole("button", { name: "保存" }));
  expect(await dialog.findByRole("alert")).toHaveTextContent("尚未确认更新");
  expect(text).toHaveValue("  <b>\n草稿  ");
  expect(screen.queryByText("简介已更新")).not.toBeInTheDocument();
});

it("持有关系读取失败时不把资料或空名单展示给用户", async () => {
  history.replaceState(null, "", "#profile");
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/shell/session": () => ({
        status: 502,
        body: {
          code: "shell.holdings_failed",
          message: "持有关系无法核实",
          trace_id: "trace",
        },
      }),
    },
  );
  render(
    <MemoryRouter initialEntries={["/home"]}>
      <App />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "shell.holdings_failed",
  );
  expect(screen.queryByText("用户角色")).toBeNull();
  expect(calls.some((c) => c.path.includes("/settings/"))).toBe(false);
});
it("未核实默认值与扩展加载失败独立展示，简介保持多行纯文本只读", async () => {
  history.replaceState(null, "", "#profile");
  const description = "<em>第一行</em>\n第二行";
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description,
            preferredName: "首选",
            contactEmail: "member@example.org",
            canEditDescription: false,
          },
          affiliations: {
            status: "ready",
            teams: [{ name: "只读团队" }],
            domains: [{ name: "所属域" }],
          },
          personalDefault: { status: "failed" },
        },
      }),
      "GET /bff/v1/custom-properties/me/values": () => ({
        status: 502,
        body: { code: "upstream.failed", message: "失败" },
      }),
    },
  );
  await openShell();
  await screen.findByText("首选");
  expect(screen.getByText(/第一行/).textContent).toBe(description);
  expect(screen.getByText(/第一行/).querySelector("em")).toBeNull();
  for (const text of ["member@example.org", "只读团队", "所属域", "查看权限"])
    expect(screen.getByText(text)).toBeVisible();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByText("编辑简介")).toBeNull();
  expect(screen.queryByRole("button", { name: "只读团队" })).toBeNull();
  expect(screen.getByText(/默认用户角色读取失败/)).toBeVisible();
  expect(screen.queryByText("未设置")).toBeNull();
  const extension = within(
    await screen.findByRole("region", { name: "自定义属性" }),
  );
  expect(await extension.findByRole("alert")).toHaveTextContent("失败");
  expect(extension.getByRole("button", { name: "重试" })).toBeEnabled();
});

it("普通失败可原稿重试，Tab 和逆向 Tab 均留在编辑层", async () => {
  const { dialog, calls, text } = await edit(422);
  const save = dialog.getByRole("button", { name: "保存" });
  const close = dialog.getByRole("button", { name: "关闭" });
  save.focus();
  await userEvent.tab();
  expect(close).toHaveFocus();
  await userEvent.tab({ shift: true });
  expect(save).toHaveFocus();
  await userEvent.click(save);
  expect(await dialog.findByRole("alert")).toHaveTextContent(
    "保存失败，请重试",
  );
  expect(save).toBeEnabled();
  await userEvent.click(save);
  expect(text).toHaveValue("  <b>\n草稿  ");
  const writes = calls.filter((c) => c.method === "PATCH");
  expect(writes).toHaveLength(2);
  expect(writes[1].body).toEqual(writes[0].body);
});

it("分组隔离团队与领域，关联读取失败可重试，系统回退不算个人保存", async () => {
  history.replaceState(null, "", "#profile");
  let failed = true;
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            preferredName: "测试姓名",
            contactEmail: null,
            canEditDescription: false,
          },
          affiliations: failed
            ? { status: "failed" }
            : {
                status: "ready",
                teams: [{ name: "测试团队" }],
                domains: [{ name: "测试领域" }],
              },
          personalDefault: { status: "ready", persona: null },
        },
      }),
    },
  );
  await openShell();
  const basic = () => within(screen.getByRole("region", { name: "基本信息" }));
  const identity = () =>
    within(screen.getByRole("region", { name: "身份与访问" }));
  await screen.findByText("测试姓名");
  expect(basic().getByText(/所属团队读取失败/)).toBeVisible();
  expect(identity().getByText(/所属领域读取失败/)).toBeVisible();
  expect(identity().getByText("用户角色").nextElementSibling).toHaveTextContent(
    /^无$/,
  );
  expect(
    identity().getByText("默认用户角色").nextElementSibling,
  ).toHaveTextContent(/^未设置$/);
  expect(identity().getByText(/工作区展示.*权限/)).toBeVisible();
  expect(identity().getByText(/个人保存/)).toBeVisible();
  failed = false;
  await userEvent.click(identity().getByRole("button", { name: "重试" }));
  await screen.findByText("测试领域");
  expect(basic().getByText("测试团队")).toBeVisible();
  expect(basic().queryByText("所属领域")).toBeNull();
  expect(identity().getByText("测试领域")).toBeVisible();
  expect(identity().queryByText("所属团队")).toBeNull();
  expect(identity().getByRole("button", { name: "查看权限" })).toBeEnabled();
});
