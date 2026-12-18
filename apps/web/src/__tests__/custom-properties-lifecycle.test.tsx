import { render, screen, act } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MyCustomPropertyValuesSection } from "../features/custom-properties";
afterEach(() => vi.unstubAllGlobals());
const values = (name: string) =>
  Response.json({
    items: [
      {
        definition: { name, fieldType: "string", supported: true },
        state: "present",
        displayValue: name,
        editable: false,
      },
    ],
  });
it("退出清空，失效信号不加载，旧响应不能污染新身份", async () => {
  let resolve!: (resp: Response) => void;
  const request = vi
    .fn()
    .mockReturnValueOnce(
      new Promise<Response>((done) => {
        resolve = done;
      }),
    )
    .mockResolvedValueOnce(values("本人值"));
  vi.stubGlobal("fetch", request);
  const first = new AbortController(),
    second = new AbortController();
  const view = render(
    <MyCustomPropertyValuesSection signal={AbortSignal.abort()} epoch={0} />,
  );
  expect(request).not.toHaveBeenCalled();
  view.rerender(
    <MyCustomPropertyValuesSection signal={first.signal} epoch={1} />,
  );
  view.rerender(
    <MyCustomPropertyValuesSection signal={second.signal} epoch={2} />,
  );
  await screen.findAllByText("本人值");
  await act(async () => resolve(values("旧值")));
  expect(screen.queryByText("旧值")).toBeNull();
  act(() => second.abort());
  expect(screen.queryByText("本人值")).toBeNull();
  expect(request).toHaveBeenCalledTimes(2);
});
it("045 装配及撤销均不预取，自定义属性模块按需加载", async () => {
  const { registerBatch } = await import("../shell/settings/batch");
  const { settingsRegistry } = await import("../shell/settings/registry");
  const load = vi.fn(() => import("../features/custom-properties"));
  const get = vi.fn();
  vi.stubGlobal("fetch", get);
  const dispose = registerBatch({ properties: load });
  try {
    expect(settingsRegistry.section("properties")).toBeDefined();
    const Values = settingsRegistry.extension()!;
    expect(load).not.toHaveBeenCalled();
    expect(get).not.toHaveBeenCalled();
    get.mockResolvedValueOnce(values("只读"));
    render(
      <Values
        epoch={1}
        signal={new AbortController().signal}
        invalidateSelf={vi.fn()}
        pushLayer={() => () => {}}
      />,
    );
    await screen.findAllByText("只读");
    expect(get).toHaveBeenCalledTimes(1);
  } finally {
    dispose();
  }
  expect(settingsRegistry.section("properties")).toBeUndefined();
  expect(settingsRegistry.extension()).toBeUndefined();
});
