import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MyCustomPropertyValuesSection } from "../features/custom-properties";
afterEach(() => vi.unstubAllGlobals());
const props = () => ({ epoch: 1, signal: new AbortController().signal });
const row = (name: string, state: string, displayValue?: string) => ({
  definition: { name, fieldType: "integer", supported: true },
  editable: false,
  state,
  displayValue,
});
it("独立读取一次，零、超限整数、空值与不可表示值分别显示", async () => {
  const request = vi.fn(async (_r: Request) =>
    Response.json({
      items: [
        row("zero", "present", "0"),
        row("hi", "present", "9007199254740993"),
        row("empty", "absent"),
        row("hidden", "unrepresentable"),
        {
          ...row("text", "present", "a  b"),
          definition: { name: "text", fieldType: "string", supported: true },
        },
      ],
    }),
  );
  vi.stubGlobal("fetch", request);
  render(<MyCustomPropertyValuesSection {...props()} />);
  expect(await screen.findByText("0")).toBeVisible();
  expect(screen.getByText("9007199254740993")).toBeVisible();
  expect(screen.getByText("未填写")).toBeVisible();
  expect(screen.getByText(/无法准确显示/)).toBeVisible();
  expect(screen.getByText("a b").textContent).toBe("a  b");
  expect(screen.queryByText("编辑")).toBeNull();
  expect(request).toHaveBeenCalledTimes(1);
  expect(request.mock.calls[0][0].url).toMatch(
    /custom-properties\/me\/values$/,
  );
});
it.each([403, 503, 200])(
  "受限或畸形结果不显示旧内容或假空值 %s",
  async (status) => {
    vi.stubGlobal("fetch", async () =>
      Response.json({ items: [row("秘密", "present")] }, { status }),
    );
    render(<MyCustomPropertyValuesSection {...props()} />);
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByText(/秘密|未填写/)).toBeNull();
  },
);

it("待配置值区与未填写分开", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ items: [], unavailable: "configuration" }),
  );
  render(<MyCustomPropertyValuesSection {...props()} />);
  expect(await screen.findByText(/尚未配置/)).toBeVisible();
  expect(screen.queryByText("暂无自定义属性")).toBeNull();
});
