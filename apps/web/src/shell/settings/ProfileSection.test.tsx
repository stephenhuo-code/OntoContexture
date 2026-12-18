import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, it, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";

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
