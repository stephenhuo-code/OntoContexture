import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CustomPropertiesSection } from "../features/custom-properties";

afterEach(() => vi.unstubAllGlobals());
const item = {
  name: "constructor.X",
  displayName: "Office",
  fieldType: "enum",
  supported: false,
  description: "办公地",
};
const catalog = {
  category: "user",
  typeRef: { type: "type", id: "5323219b-c546-4639-aff7-0b91e87b00a8" },
  items: [item],
  createTypes: [],
  canEdit: false,
  canCreate: false,
};
const props = () => ({
  epoch: 1,
  signal: new AbortController().signal,
  remember: vi.fn(),
});

it("只取当前类别，按完整属性名或显示名本地搜索，无匹配和空集分开", async () => {
  const request = vi.fn(async (r: Request) =>
    Response.json(
      r.url.endsWith("/table")
        ? { ...catalog, category: "table", items: [] }
        : catalog,
    ),
  );
  vi.stubGlobal("fetch", request);
  const context = props();
  render(<CustomPropertiesSection {...context} />);
  expect(request).not.toHaveBeenCalled();
  for (const text of [
    "数据资产",
    "数据治理",
    "用户与团队",
    "为数据表定义额外的业务属性",
    "为业务术语定义额外的描述信息",
    "为用户资料定义额外的信息字段",
  ])
    expect(screen.getByText(text)).toBeVisible();
  expect(screen.queryByRole("searchbox")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  expect(await screen.findByText("Office")).toBeVisible();
  expect(
    screen.getAllByRole("columnheader").map((el) => el.textContent),
  ).toEqual(["属性名称", "显示名称", "类型", "描述", "操作"]);
  expect(screen.getByText("只读")).toBeVisible();
  expect(screen.queryByText("新增属性")).toBeNull();
  const search = screen.getByRole("searchbox");
  for (const value of ["oFFIce", "Constructor.x"]) {
    fireEvent.change(search, { target: { value } });
    expect(screen.getByText("Office")).toBeVisible();
  }
  fireEvent.change(search, { target: { value: "missing" } });
  expect(screen.getByText(/没有匹配/)).toBeVisible();
  fireEvent.click(screen.getByText("清除筛选"));
  expect(request).toHaveBeenCalledTimes(1);
  expect(request.mock.calls[0][0].url).toMatch(/definitions\/user$/);
  fireEvent.click(screen.getByRole("button", { name: "返回分类" }));
  fireEvent.click(screen.getByRole("button", { name: "表" }));
  expect(screen.queryByText("Office")).toBeNull();
  expect(await screen.findByText(/未找到自定义属性/)).toBeVisible();
  expect(request).toHaveBeenCalledTimes(2);
  expect(JSON.stringify(context.remember.mock.calls)).not.toContain("办公地");
});

it("加载失败重试并拒绝类别误配", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ ...catalog, category: "user" }))
    .mockResolvedValueOnce(
      Response.json({ ...catalog, category: "glossaryTerm" }),
    );
  vi.stubGlobal("fetch", request);
  render(
    <CustomPropertiesSection
      {...props()}
      restored={{ category: "glossaryTerm", query: "office", scroll: 0 }}
    />,
  );
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.queryByText("Office")).toBeNull();
  fireEvent.click(screen.getByText(/重试/));
  expect(await screen.findByText("Office")).toBeVisible();
  expect(request.mock.calls[0][0].url).toMatch(/definitions\/glossaryTerm$/);
});

it("配置缺失不冒充空目录，能同时保留已读取定义", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ ...catalog, items: [], unavailable: ["configuration"] }),
    )
    .mockResolvedValueOnce(
      Response.json({
        ...catalog,
        category: "table",
        unavailable: ["fieldTypes"],
      }),
    );
  vi.stubGlobal("fetch", request);
  render(<CustomPropertiesSection {...props()} />);
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  expect(await screen.findByText(/尚未配置/)).toBeVisible();
  expect(screen.queryByText("未找到自定义属性")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "返回分类" }));
  fireEvent.click(screen.getByRole("button", { name: "表" }));
  expect(await screen.findByText("Office")).toBeVisible();
  expect(screen.getByText(/无法读取可用类型/)).toBeVisible();
});

it("类型与关键字组合筛选，返回恢复卡片焦点，切换身份清空结果", async () => {
  const request = vi.fn(async () =>
    Response.json({
      ...catalog,
      items: [item, { name: "count", fieldType: "integer", supported: true }],
    }),
  );
  vi.stubGlobal("fetch", request);
  const ui = render(<CustomPropertiesSection {...props()} />);
  const user = () => screen.getByRole("button", { name: "用户" });
  fireEvent.click(user());
  await screen.findByText("Office");
  const type = screen.getByRole("combobox", { name: "筛选类型" });
  expect(screen.getAllByRole("option").map((el) => el.textContent)).toEqual([
    "全部类型",
    "整数",
    "enum",
  ]);
  fireEvent.change(type, { target: { value: "integer" } });
  expect(screen.queryByText("Office")).toBeNull();
  expect(screen.getByText("count")).toBeVisible();
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "Office" },
  });
  fireEvent.click(screen.getByText("清除筛选"));
  expect(screen.getByRole("searchbox")).toHaveValue("");
  expect(type).toHaveValue("");
  expect(screen.getAllByRole("row")).toHaveLength(3);
  expect(request).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "返回分类" }));
  expect(user()).toHaveFocus();
  fireEvent.click(user());
  await screen.findByText("Office");
  ui.rerender(<CustomPropertiesSection {...props()} epoch={2} />);
  expect(user()).toBeVisible();
  expect(screen.queryByText("Office")).toBeNull();
  expect(request).toHaveBeenCalledTimes(2);
});
it("空定义仅在获准时提供一个新增入口", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({
        ...catalog,
        items: [],
        canCreate: true,
        createTypes: ["string"],
        revision: "r",
      }),
    ),
  );
  render(
    <CustomPropertiesSection
      {...props()}
      write={async () => {
        throw new Error("此场景只打开编辑器");
      }}
      restored={{ category: "user" }}
    />,
  );
  await screen.findByText("未找到自定义属性");
  fireEvent.click(screen.getByRole("button", { name: "新增属性" }));
  expect(screen.getByRole("dialog", { name: "新增用户属性" })).toBeVisible();
});
