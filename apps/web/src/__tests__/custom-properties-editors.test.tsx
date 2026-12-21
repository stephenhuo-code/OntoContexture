import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { ApiFailure } from "../api";
import {
  MyCustomPropertyValuesSection,
  CustomPropertiesSection,
} from "../features/custom-properties";

afterEach(() => vi.unstubAllGlobals());
const definition = {
  name: "a.b",
  displayName: "原名",
  fieldType: "string",
  description: "原说明",
  supported: true,
};
const historical = { name: "old", fieldType: "boolean", supported: false };
const done = { status: "completed" };
function setup(
  fieldType = "string",
  displayValue = "原值",
  active = true,
  overrides: object = {},
) {
  const controller = new AbortController();
  const write = vi.fn().mockResolvedValue(done),
    invalidateSelf = vi.fn(),
    invalidateDefinitions = vi.fn(),
    unregister = vi.fn(),
    pushLayer = vi.fn((_dismiss: () => void) => unregister);
  const props = {
    epoch: 1,
    signal: controller.signal,
    write: active ? write : undefined,
    pushLayer,
    invalidateSelf,
    invalidateDefinitions,
    remember: vi.fn(),
  };
  const data =
    fieldType === "catalog"
      ? {
          category: "user",
          typeRef: { type: "type", id: "type" },
          revision: "base",
          canCreate: true,
          canEdit: true,
          createTypes: ["string", "integer"],
          items: [definition, historical],
        }
      : {
          revision: "base",
          items: [
            {
              definition: { ...definition, fieldType },
              state: "present",
              displayValue,
              editable: true,
            },
            { definition: historical, state: "absent", editable: true },
          ],
        };
  const get = vi.fn(async () => Response.json({ ...data, ...overrides }));
  vi.stubGlobal("fetch", get);
  render(
    <MemoryRouter>
      {fieldType === "catalog" ? (
        <CustomPropertiesSection {...props} restored={{ category: "user" }} />
      ) : (
        <MyCustomPropertyValuesSection {...props} />
      )}
    </MemoryRouter>,
  );
  return {
    write,
    get,
    controller,
    pushLayer,
    unregister,
    invalidateSelf,
    invalidateDefinitions,
  };
}
function change(field: HTMLElement, value: string) {
  fireEvent.change(field, { target: { value } });
}
const save = () =>
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
async function edit() {
  const opener = await screen.findByRole("button", { name: /编辑.*原名/ });
  opener.focus();
  fireEvent.click(opener);
  return opener;
}
it.each([
  ["string", "原值", false],
  ["integer", "9007199254740992", true],
  ["catalog", "", false],
] as const)("无写适配器或精度超限只读 %s", async (kind, value, active) => {
  setup(kind, value, active);
  await screen.findByText("原名");
  expect(screen.queryByRole("button", { name: /编辑|新增/ })).toBeNull();
});
it("定义原键和类型锁定，仅清除显示名", async () => {
  const { write } = setup("catalog");
  await edit();
  const modal = within(screen.getByRole("dialog"));
  expect(modal.getByLabelText("属性名")).toBeDisabled();
  expect(modal.getByLabelText("类型")).toBeDisabled();
  change(modal.getByLabelText(/显示名/), "  ");
  save();
  expect(write).toHaveBeenCalledWith(
    {
      kind: "edit",
      category: "user",
      body: { revision: "base", name: "a.b", displayName: null },
    },
    expect.any(AbortSignal),
  );
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});
it("新增检查原长、字符、全量历史键与描述，保留点号", async () => {
  const { write } = setup("catalog");
  fireEvent.click(await screen.findByRole("button", { name: /新增/ }));
  const name = screen.getByLabelText("属性名");
  change(name, "valid");
  save();
  expect(write).not.toHaveBeenCalled();
  change(screen.getByLabelText("描述"), " 描述 ");
  for (const bad of ["", " bad", "x/", "x".repeat(257), "OLD ", "A.B"]) {
    change(name, bad);
    save();
    expect(write).not.toHaveBeenCalled();
  }
  change(name, "a.c ");
  change(screen.getByLabelText("类型"), "integer");
  save();
  expect(write).toHaveBeenCalledWith(
    {
      kind: "create",
      category: "user",
      body: {
        name: "a.c",
        description: "描述",
        fieldType: "integer",
        revision: "base",
      },
    },
    expect.any(AbortSignal),
  );
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});
it("整数按原文精确校验，零与清空不同", async () => {
  const { write, invalidateSelf } = setup("integer", "1");
  await edit();
  const input = screen.getByRole("textbox");
  for (const bad of [
    "1.5",
    "+2",
    "1e3",
    "-9007199254740992",
    "9007199254740992",
  ]) {
    change(input, bad);
    save();
    expect(screen.getByRole("alert")).toHaveTextContent("9007199254740991");
    expect(write).not.toHaveBeenCalled();
  }
  change(input, " -000 ");
  save();
  await waitFor(() => expect(invalidateSelf).toHaveBeenCalledOnce());
  expect(write.mock.calls[0][0].body.value).toBe("0");
});
it.each([
  ["  a  b  ", "a  b"],
  ["　 ", null],
])("文本失败保留原稿再提交 %s", async (raw, value) => {
  const { write, invalidateSelf } = setup();
  write.mockRejectedValueOnce(new ApiFailure(422));
  await edit();
  expect(screen.getByText(/清除此项/)).toBeVisible();
  change(screen.getByRole("textbox"), raw);
  save();
  await screen.findByRole("alert");
  expect(screen.getByRole("textbox")).toHaveValue(raw);
  save();
  expect(write.mock.calls[1][0]).toEqual({
    kind: "value",
    body: { revision: "base", name: "a.b", value },
  });
  await waitFor(() => expect(invalidateSelf).toHaveBeenCalledOnce());
});
it("取消释放宿主层和焦点", async () => {
  const { pushLayer, unregister, write } = setup();
  const opener = await edit();
  act(() => pushLayer.mock.calls[0][0]());
  expect(opener).toHaveFocus();
  expect(unregister).toHaveBeenCalledOnce();
  expect(write).not.toHaveBeenCalled();
});
it.each(["conflict", "unknown", "approval", "processing", "pending"])(
  "待核实或冲突不能重放 %s",
  async (mode) => {
    const { write, get, invalidateSelf } = setup();
    if (mode === "conflict")
      write.mockRejectedValueOnce(
        new ApiFailure(409, {
          code: "properties.conflict",
          message: "冲突",
          trace_id: "",
        }),
      );
    else if (mode === "unknown")
      write.mockRejectedValueOnce(new ApiFailure(502));
    else
      write.mockResolvedValueOnce(
        mode === "approval"
          ? { status: "pending_approval" }
          : mode === "processing"
            ? { status: "in_progress" }
            : { ...done, pendingChangeCount: 1 },
      );
    await edit();
    change(screen.getByRole("textbox"), "原稿 ");
    save();
    const reread = await screen.findByRole("button", { name: /重新读取/ });
    expect(screen.getByRole("textbox")).toHaveValue("原稿 ");
    expect(screen.queryByText(/已保存/)).toBeNull();
    expect(invalidateSelf).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "保存" })).toBeNull();
    fireEvent.click(reread);
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
    expect(write).toHaveBeenCalledOnce();
  },
);
it("失权立即清稿并复核", async () => {
  const { write, get } = setup();
  write.mockRejectedValueOnce(new ApiFailure(403));
  await edit();
  get.mockResolvedValueOnce(Response.json({}, { status: 403 }));
  change(screen.getByRole("textbox"), "敏感原稿");
  save();
  await screen.findByRole("alert");
  expect(screen.queryByDisplayValue("敏感原稿")).toBeNull();
  expect(screen.queryByText("原值")).toBeNull();
});
it("提交锁与身份失效拦截迟到成功", async () => {
  const { write, controller, invalidateSelf } = setup();
  let resolve!: (v: unknown) => void;
  write.mockReturnValueOnce(new Promise((r) => (resolve = r)));
  await edit();
  change(screen.getByRole("textbox"), "敏感");
  save();
  save();
  expect(write).toHaveBeenCalledOnce();
  act(() => controller.abort());
  await act(async () => resolve(done));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(invalidateSelf).not.toHaveBeenCalled();
  expect(write.mock.calls[0][1].aborted).toBe(true);
});
it("宿主重绘提供新的层注册函数，不丢失在途结果", async () => {
  const signal = new AbortController().signal;
  const write = vi.fn(),
    invalidateSelf = vi.fn();
  let resolve!: (v: unknown) => void;
  write.mockReturnValueOnce(new Promise((r) => (resolve = r)));
  const profile = () => (
    <MyCustomPropertyValuesSection
      epoch={1}
      signal={signal}
      write={write}
      invalidateSelf={invalidateSelf}
      pushLayer={() => () => {}}
    />
  );
  vi.stubGlobal("fetch", async () =>
    Response.json({
      revision: "base",
      items: [{ definition, editable: true, state: "absent" }],
    }),
  );
  const view = render(profile());
  await edit();
  change(screen.getByRole("textbox"), "草稿");
  save();
  view.rerender(profile());
  await act(async () => resolve(done));
  expect(invalidateSelf).toHaveBeenCalledOnce();
});
it("读取 401 通知设置宿主撤销旧身份", async () => {
  const expired = vi.fn();
  window.addEventListener("settings-expired", expired);
  try {
    vi.stubGlobal("fetch", async () => Response.json({}, { status: 401 }));
    render(
      <MyCustomPropertyValuesSection
        epoch={1}
        signal={new AbortController().signal}
      />,
    );
    await screen.findByRole("alert");
    expect(expired).toHaveBeenCalledOnce();
  } finally {
    window.removeEventListener("settings-expired", expired);
  }
});
it("撤回权限时清除定义原稿，下一次读取不显示旧类别", async () => {
  const { get, write } = setup("catalog");
  write.mockRejectedValueOnce(new ApiFailure(403));
  await edit();
  get.mockResolvedValueOnce(Response.json({}, { status: 403 }));
  change(screen.getByLabelText("描述"), "敏感说明");
  save();
  await screen.findByRole("alert");
  expect(screen.queryByDisplayValue("敏感说明")).toBeNull();
  expect(screen.queryByText("原名")).toBeNull();
});
it.each([
  ["-9007199254740991", "-9007199254740991"],
  [" 9007199254740991 ", "9007199254740991"],
  ["000023", "23"],
])("整数无损编辑 %s", async (text, value) => {
  const { write } = setup("integer", "0");
  await edit();
  change(screen.getByRole("textbox"), text);
  save();
  expect(write.mock.calls[0][0].body.value).toBe(value);
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});
it("编辑中身份失效后旧草稿不可见，禁止切换至其他人", async () => {
  const { controller, write } = setup();
  await edit();
  change(screen.getByRole("textbox"), "草稿");
  act(() => controller.abort());
  expect(screen.queryByDisplayValue("草稿")).toBeNull();
  expect(write).not.toHaveBeenCalled();
});
it("仅有编辑能力可改现有说明，不能新增、编辑历史定义或重写未变化字段", async () => {
  const write = vi.fn().mockResolvedValue(done);
  const get = vi.fn(async () =>
    Response.json({
      category: "user",
      typeRef: { type: "type", id: "type" },
      revision: "r",
      canCreate: false,
      canEdit: true,
      createTypes: [],
      items: [definition, historical],
    }),
  );
  vi.stubGlobal("fetch", get);
  render(
    <CustomPropertiesSection
      restored={{ category: "user" }}
      epoch={1}
      signal={new AbortController().signal}
      write={write}
      remember={vi.fn()}
    />,
  );
  await edit();
  expect(screen.queryByRole("button", { name: /新增|编辑 old/ })).toBeNull();
  change(screen.getByLabelText("描述"), " 新说明 ");
  save();
  expect(write.mock.calls[0][0].body).toEqual({
    revision: "r",
    name: "a.b",
    description: "新说明",
  });
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
});

it.each(["conflict", "pending", "unknown"])(
  "从宿主关闭 %s 后须重新核权才能再次编辑",
  async (mode) => {
    const { get, write, pushLayer } = setup();
    if (mode === "pending")
      write.mockResolvedValueOnce({
        status: "pending_approval",
        changeRequestId: "id",
      });
    else
      write.mockRejectedValueOnce(
        mode === "conflict"
          ? new ApiFailure(409, {
              code: "properties.conflict",
              message: "冲突",
              trace_id: "",
            })
          : new ApiFailure(502),
      );
    await edit();
    change(screen.getByRole("textbox"), "旧稿");
    save();
    await screen.findByText("重新读取");
    get.mockResolvedValueOnce(Response.json({}, { status: 403 }));
    act(() => pushLayer.mock.calls[0][0]());
    expect(get).toHaveBeenCalledTimes(2);
    expect(screen.queryByDisplayValue("旧稿")).toBeNull();
    expect(screen.queryByRole("button", { name: /编辑/ })).toBeNull();
    await screen.findByRole("alert");
    expect(write).toHaveBeenCalledOnce();
  },
);

it.each([
  { status: "pending_approval" },
  { status: "completed", jobId: "pending" },
  { status: "completed", changeRequestId: "pending" },
  { status: "completed", pendingChangeCount: -1 },
])("不完整或矛盾结果保持未确认 $status", async (outcome) => {
  const { write, invalidateSelf } = setup();
  write.mockResolvedValueOnce(outcome);
  await edit();
  change(screen.getByRole("textbox"), "新值");
  save();
  expect(await screen.findByRole("alert")).toHaveTextContent("未确认");
  expect(invalidateSelf).not.toHaveBeenCalled();
});

it("同名展示仍按含点与转义字符的原键清空零，冲突主动重读后使用新版本", async () => {
  const write = vi
    .fn()
    .mockRejectedValueOnce(
      new ApiFailure(409, {
        code: "properties.conflict",
        message: "冲突",
        trace_id: "",
      }),
    )
    .mockResolvedValueOnce(done);
  const name = "A.b~/0";
  const rows = [name, "a.b~/0"].map((key) => ({
    definition: { ...definition, name: key, fieldType: "integer" },
    editable: true,
    state: "present",
    displayValue: "0",
  }));
  let count = 0;
  const get = vi.fn(async () =>
    Response.json({
      items: count ? [...rows].reverse() : rows,
      revision: String(++count),
    }),
  );
  vi.stubGlobal("fetch", get);
  render(
    <MyCustomPropertyValuesSection
      epoch={1}
      signal={new AbortController().signal}
      write={write}
      pushLayer={() => () => {}}
    />,
  );
  async function open() {
    const key = await screen.findByText(/A\.b~\/0/);
    fireEvent.click(within(key.closest("li")!).getByRole("button"));
    change(screen.getByRole("textbox"), "   ");
    save();
  }
  await open();
  expect(await screen.findByRole("alert")).toHaveTextContent("冲突");
  expect(screen.getByRole("textbox")).toHaveValue("   ");
  fireEvent.click(screen.getByText("重新读取"));
  await open();
  await waitFor(() => expect(get).toHaveBeenCalledTimes(3));
  expect(write.mock.calls.map(([x]) => x.body)).toEqual(
    ["1", "2"].map((revision) => ({ name, revision, value: null })),
  );
});

it("定义重名失败可重试，冲突遮罩退出后不沿用旧基线", async () => {
  const { get, write } = setup("catalog");
  write
    .mockRejectedValueOnce(
      new ApiFailure(409, {
        code: "properties.name_conflict",
        message: "重名",
        trace_id: "",
      }),
    )
    .mockRejectedValueOnce(
      new ApiFailure(409, {
        code: "properties.conflict",
        message: "冲突",
        trace_id: "",
      }),
    );
  fireEvent.click(await screen.findByText("新增属性"));
  change(screen.getByLabelText("属性名"), "valid ");
  change(screen.getByLabelText("描述"), "  d  ");
  save();
  await screen.findByText("属性名已存在");
  expect(screen.getByLabelText("描述")).toHaveValue("  d  ");
  change(screen.getByLabelText("属性名"), "valid2");
  save();
  await screen.findByText("重新读取");
  fireEvent.click(screen.getByRole("dialog").parentElement!);
  expect(get).toHaveBeenCalledTimes(2);
});

it.each([
  ["permissions", false, false],
  ["configuration", false, false],
  ["createProtection", false, true],
  ["fieldTypes", false, true],
  ["editProtection", true, false],
] as const)(
  "限制与许可矛盾时分别收紧 %s",
  async (reason, create, editAllowed) => {
    setup("catalog", "", true, { unavailable: [reason] });
    await screen.findByText("原名");
    expect(!!screen.queryByRole("button", { name: "新增属性" })).toBe(create);
    expect(!!screen.queryByRole("button", { name: /编辑/ })).toBe(editAllowed);
  },
);
it.each([
  { unavailable: "editProtection" },
  { unavailable: "permissions" },
  { revision: 42 },
  {
    items: [
      {
        definition: { ...definition, name: "rolesCode" },
        state: "absent",
        editable: true,
      },
    ],
  },
])("本人值不能靠单项标志开启编辑 %j", async (overrides) => {
  setup("string", "原值", true, overrides);
  await screen.findByText("原名");
  expect(screen.queryByRole("button", { name: /编辑/ })).toBeNull();
});

it.each(["user", "table", "glossaryTerm"] as const)(
  "定义读回完成后仅失效相应类别及关联本人 %s",
  async (category) => {
    const { write, invalidateDefinitions, invalidateSelf, get } =
      setup("catalog");
    if (category !== "user") {
      await screen.findByText("原名");
      get.mockResolvedValue(
        Response.json({
          category,
          typeRef: { type: "type", id: "id" },
          revision: "v",
          canCreate: false,
          canEdit: true,
          items: [definition],
          createTypes: [],
        }),
      );
      fireEvent.click(screen.getByRole("button", { name: "返回分类" }));
      fireEvent.click(
        screen.getByRole("button", {
          name: category === "table" ? "表" : "术语",
        }),
      );
    }
    await edit();
    const field = screen.getByLabelText("描述");
    change(field, "changed");
    write.mockRejectedValueOnce(new ApiFailure(422));
    save();
    await screen.findByRole("alert");
    expect(field).toHaveValue("changed");
    expect(invalidateDefinitions).not.toHaveBeenCalled();
    save();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(invalidateDefinitions).toHaveBeenCalledExactlyOnceWith(category);
    expect(invalidateSelf).toHaveBeenCalledTimes(category === "user" ? 1 : 0);
  },
);

it.each(["catalog", "string"])(
  "明确的普通 409 不冒充版本冲突，原稿可修正并只在确认后刷新 %s",
  async (kind) => {
    const { write, get, invalidateSelf, invalidateDefinitions } = setup(kind);
    write.mockRejectedValueOnce(
      new ApiFailure(409, {
        code: "upstream.rejected",
        message: "private",
        trace_id: "",
      }),
    );
    await edit();
    const input =
      kind === "catalog"
        ? screen.getByLabelText("描述")
        : screen.getByRole("textbox");
    change(input, "  draft  ");
    save();
    const notice = await screen.findByRole("alert");
    expect(notice).not.toHaveTextContent(/冲突|未确认|private/);
    expect(input).toHaveValue("  draft  ");
    expect(input).toBeEnabled();
    expect(get).toHaveBeenCalledOnce();
    expect(invalidateSelf).not.toHaveBeenCalled();
    expect(invalidateDefinitions).not.toHaveBeenCalled();
    change(input, "  corrected  ");
    save();
    await waitFor(() => expect(invalidateSelf).toHaveBeenCalledOnce());
    expect(invalidateDefinitions).toHaveBeenCalledTimes(
      kind === "catalog" ? 1 : 0,
    );
    expect(write).toHaveBeenCalledTimes(2);
    expect(write.mock.calls[1][0].body).toEqual({
      name: "a.b",
      revision: "base",
      [kind === "catalog" ? "description" : "value"]: "corrected",
    });
  },
);
it.each([
  ["catalog", "原说明"],
  ["integer", "-000"],
  ["string", " 原值 "],
])("等值提交不产生写入和关联刷新 %s", async (kind, text) => {
  const { write, get, invalidateSelf, invalidateDefinitions } = setup(
    kind,
    kind === "integer" ? "0" : "原值",
  );
  await edit();
  change(
    kind === "catalog"
      ? screen.getByLabelText("描述")
      : screen.getByRole("textbox"),
    text,
  );
  save();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(write).not.toHaveBeenCalled();
  expect(get).toHaveBeenCalledOnce();
  expect(invalidateSelf).not.toHaveBeenCalled();
  expect(invalidateDefinitions).not.toHaveBeenCalled();
});

it.each([{ unavailable: ["unexpected"] }, { unavailable: null }])(
  "无法辨认的限制不授予写能力 %j",
  async (overrides) => {
    setup("catalog", "", true, overrides);
    await screen.findByText("原名");
    expect(screen.queryByRole("button", { name: /新增|编辑/ })).toBeNull();
  },
);

it.each([
  { status: "completed", pendingChangeCount: null },
  { status: "unknown", pendingChangeCount: 2 },
  { status: "completed", jobId: null },
])("不完整结果锁定原稿且不失效 %j", async (outcome) => {
  const { write, invalidateSelf } = setup();
  write.mockResolvedValue(outcome);
  await edit();
  change(screen.getByRole("textbox"), "draft");
  save();
  expect(await screen.findByRole("alert")).toHaveTextContent("未确认");
  expect(screen.getByRole("textbox")).toHaveValue("draft");
  expect(invalidateSelf).not.toHaveBeenCalled();
});

it.each(["create", "edit", "value"] as const)(
  "编辑器经生成客户端只提交一次 %s，冲突保留原稿",
  async (kind) => {
    const { browserWriter } =
      await import("../features/custom-properties/write");
    const seen: Request[] = [];
    const fetcher = vi.fn(async (request: Request) => {
      seen.push(request);
      if (request.method !== "GET")
        return Response.json(
          { code: "properties.conflict", message: "private" },
          { status: 409 },
        );
      return Response.json(
        kind === "value"
          ? {
              revision: "v1",
              items: [
                {
                  definition,
                  editable: true,
                  state: "present",
                  displayValue: "old",
                },
              ],
            }
          : {
              category: "user",
              revision: "v1",
              canEdit: true,
              canCreate: true,
              createTypes: ["string", "integer"],
              items: [definition],
              typeRef: { type: "type", id: "type" },
            },
      );
    });
    vi.stubGlobal("fetch", fetcher);
    const props = {
      epoch: 1,
      signal: new AbortController().signal,
      remember: vi.fn(),
      write: browserWriter([kind]),
    };
    render(
      <MemoryRouter>
        {kind === "value" ? (
          <MyCustomPropertyValuesSection {...props} />
        ) : (
          <CustomPropertiesSection {...props} restored={{ category: "user" }} />
        )}
      </MemoryRouter>,
    );
    if (kind === "create")
      fireEvent.click(await screen.findByRole("button", { name: "新增属性" }));
    else await edit();
    const dialog = within(screen.getByRole("dialog"));
    if (kind === "create") change(dialog.getByLabelText("属性名"), "new  ");
    const field =
      kind === "value"
        ? dialog.getByRole("textbox")
        : dialog.getByLabelText("描述");
    change(field, "  retry  here  ");
    save();
    expect(await screen.findByRole("alert")).toHaveTextContent("冲突");
    expect(field).toHaveValue("  retry  here  ");
    expect(seen).toHaveLength(2);
    const req = seen[1];
    expect(req.method).toBe(kind === "create" ? "POST" : "PATCH");
    expect(new URL(req.url).pathname).toBe(
      "/bff/v1/custom-properties/" +
        (kind === "value" ? "me/values" : "definitions/user"),
    );
    expect(req.headers.has("if-match")).toBe(false);
    expect(req.credentials).toBe("same-origin");
    expect(await req.json()).toEqual({
      revision: "v1",
      name: kind === "create" ? "new" : "a.b",
      ...(kind === "value"
        ? { value: "retry  here" }
        : { description: "retry  here" }),
      ...(kind === "create" ? { fieldType: "string" } : {}),
    });
    expect(dialog.queryByRole("button", { name: "保存" })).toBeNull();
    fireEvent.click(dialog.getByText("重新读取"));
    await waitFor(() => expect(seen).toHaveLength(3));
    expect(seen[2].method).toBe("GET");
  },
);
it("未准入及跨操作的写请求均不发送", async () => {
  const { browserWriter } = await import("../features/custom-properties/write");
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  expect(browserWriter()).toBeUndefined();
  const write = browserWriter(["edit"]);
  await expect(
    write!(
      { kind: "value", body: { revision: "v", name: "k", value: null } },
      new AbortController().signal,
    ),
  ).rejects.toThrow();
  expect(fetcher).not.toHaveBeenCalled();
});

it.each([
  ["catalog", {}],
  ["catalog", "configuration"],
  ["catalog", [{}]],
  ["catalog", ["configuration"]],
  ["string", {}],
  ["string", ["configuration"]],
  ["string", "configuration"],
  ["string", "unexpected"],
  ["string", null],
] as const)(
  "异常限制响应保持只读且不猜测配置 %s %j",
  async (kind, unavailable) => {
    const { write } = setup(kind, "原值", true, { unavailable });
    expect(await screen.findByText("原名")).toBeVisible();
    expect(screen.queryByRole("button", { name: /新增|编辑/ })).toBeNull();
    const configuration =
      kind === "catalog"
        ? Array.isArray(unavailable) && unavailable[0] === "configuration"
        : unavailable === "configuration";
    expect(!!screen.queryByText(/尚未配置/)).toBe(configuration);
    expect(write).not.toHaveBeenCalled();
  },
);

it.each([200, 202, 401, 403, 422, 503])(
  "生成客户端清空原键只接受契约响应且不重试 %i",
  async (status) => {
    const { browserWriter } =
      await import("../features/custom-properties/write");
    const body = { revision: "v1", name: "a.b~/0", value: null };
    const outcome = { status: "pending_approval", changeRequestId: "test" };
    const fetcher = vi.fn(async (req: Request) => {
      expect(req.method).toBe("PATCH");
      expect(await req.json()).toEqual(body);
      return Response.json(
        status < 300
          ? outcome
          : { code: "upstream.rejected", message: "detail" },
        { status },
      );
    });
    vi.stubGlobal("fetch", fetcher);
    const controller = new AbortController();
    const write = browserWriter(["value"])!;
    const submit = () => write({ kind: "value", body }, controller.signal);
    if (status === 200) await expect(submit()).resolves.toEqual(outcome);
    else await expect(submit()).rejects.toMatchObject({ status });
    controller.abort();
    await expect(submit()).rejects.toMatchObject({ name: "AbortError" });
    expect(fetcher).toHaveBeenCalledTimes(1);
  },
);
