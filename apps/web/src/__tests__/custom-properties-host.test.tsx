import { screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
  window.localStorage.clear();
});
it.each(["visible", "unknown", "denied"])(
  "045 宿主直达只在通过权限后挂载正文 %s",
  async (properties) => {
    history.replaceState(null, "", "#properties");
    const calls = stubShellApi(
      {},
      {
        "GET /bff/v1/settings/access": () => ({
          body: { personal: "visible", properties },
        }),
        "GET /bff/v1/custom-properties/definitions/user": () => ({
          body: {
            category: "user",
            typeRef: {
              type: "type",
              id: "5323219b-c546-4639-aff7-0b91e87b00a8",
            },
            canCreate: false,
            canEdit: false,
            createTypes: [],
            items: [
              { name: "current.key", fieldType: "string", supported: true },
            ],
          },
        }),
      },
    );
    await openShell();
    if (properties === "visible") {
      // openShell 只等账号就绪。授权后才会懒加载分区，挂载后再等定义请求。
      await screen.findByRole(
        "region",
        { name: "自定义属性" },
        { timeout: 8000 },
      );
      expect(await screen.findByText("current.key")).toBeVisible();
      expect(
        screen.queryByRole("button", { name: /新增属性|编辑 current/ }),
      ).toBeNull();
    } else {
      await screen.findByText(
        properties === "denied" ? /无权访问/ : /无法核实权限/,
      );
      expect(screen.queryByText("current.key")).toBeNull();
    }
    expect(
      calls.filter((c) => c.path.startsWith("/bff/v1/custom-properties/")),
    ).toHaveLength(properties === "visible" ? 1 : 0);
  },
  15000,
);

it("本人值读回后刷新资料，重新聚焦仍有资格时保留草稿和原基线", async () => {
  const batch = await import("../shell/settings/batch");
  const { fireEvent, waitFor } = await import("@testing-library/react");
  const original = batch.registerBatch;
  const write = vi.fn().mockResolvedValue({ status: "completed" });
  const register = vi
    .spyOn(batch, "registerBatch")
    .mockImplementation((entries) =>
      original({
        ...entries,
        properties: async () => {
          const module = await import("../features/custom-properties");
          return {
            ...module,
            MyCustomPropertyValuesSection: (props) => (
              <module.MyCustomPropertyValuesSection {...props} write={write} />
            ),
          };
        },
      }),
    );
  history.replaceState(null, "", "#profile");
  let profile = 0,
    read = 0;
  const calls = stubShellApi(
    { loginInstance: "b".repeat(64) },
    {
      "GET /bff/v1/settings/access": () => ({
        body: { personal: "visible", properties: "denied" },
      }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description: ++profile === 1 ? "编辑前简介" : "刷新后简介",
            preferredName: null,
            contactEmail: null,
            canEditDescription: true,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "failed" },
        },
      }),
      "GET /bff/v1/custom-properties/me/values": () => ({
        body: {
          revision: "v" + ++read,
          items: [
            {
              definition: { name: "a.b", fieldType: "string", supported: true },
              state: "present",
              displayValue: write.mock.calls.length ? "新  值" : "原值",
              editable: true,
            },
          ],
        },
      }),
    },
  );
  try {
    await openShell();
    fireEvent.click(
      await screen.findByRole(
        "button",
        { name: "编辑 a.b" },
        { timeout: 8000 },
      ),
    );
    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: " 新  值 " } });
    const checks = () =>
      calls.filter((c) => c.path === "/bff/v1/settings/access").length;
    const before = checks();
    fireEvent.focus(window);
    await waitFor(() => expect(checks()).toBeGreaterThan(before));
    expect(input).toHaveValue(" 新  值 ");
    fireEvent.click(screen.getByRole("button", { name: "保存" }));
    await screen.findByText("刷新后简介", {}, { timeout: 8000 });
    expect((await screen.findByText("新 值")).textContent).toBe("新  值");
    expect(write).toHaveBeenCalledOnce();
    expect(write.mock.calls[0][0]).toEqual({
      kind: "value",
      body: { name: "a.b", revision: "v1", value: "新  值" },
    });
    expect(calls.some((c) => c.path.includes("/definitions/"))).toBe(false);
    expect(read).toBe(2);
  } finally {
    register.mockRestore();
  }
}, 20000);
