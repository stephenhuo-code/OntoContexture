import { browser } from "../../browser";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, it, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
import {
  shellSession,
  QE,
  SQE,
  DEFAULT_NAV,
} from "../../../__tests__/shell-fixtures";

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

const session = { isAdmin: true, loginInstance: "a".repeat(64) };
const user = {
  type: "user",
  id: "33333333-3333-4333-8333-333333333333",
  name: "member-test",
};
const persona = {
  type: "persona",
  id: SQE.id,
  displayName: SQE.name,
  name: SQE.fqn,
  systemDefault: false,
  directCount: 1,
  nameCollision: false,
};

async function detail() {
  history.replaceState(null, "", "#personas");
  const calls = stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({
      body: {
        personal: "visible",
        personas: "visible",
        navigation: "visible",
        members: "visible",
        memberUsers: "visible",
        memberTeams: "denied",
      },
    }),
    "GET /bff/v1/personas": () => ({
      body: { items: [persona], canCreate: false, canCreateWithMembers: false },
    }),
    ["GET /bff/v1/personas/" + SQE.id]: () => ({
      body: { ...persona, directMembers: [user] },
    }),
    ["GET /bff/v1/members/users/" + user.id]: () => ({
      body: {
        user,
        description: "本人有权读取的成员简介",
        roles: { state: "denied" },
        teams: { state: "denied" },
        personas: { state: "denied" },
      },
    }),
    "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE, SQE] } }),
    ["GET /bff/v1/shell/navigation/" + SQE.id]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  await userEvent.click(
    await screen.findByText(SQE.fqn, {}, { timeout: 8000 }),
  );
  await screen.findByText(user.name);
  return calls;
}

it("046 直接成员按 UUID 打开 047，Esc 仅返回并重新读取来源详情", async () => {
  const calls = await detail();
  await userEvent.click(screen.getByText(user.name));
  await screen.findByText("本人有权读取的成员简介", {}, { timeout: 8000 });
  await userEvent.keyboard("{Escape}");
  await screen.findByText("定制导航");
  expect(
    calls.filter((c) => c.path === "/bff/v1/personas/" + SQE.id),
  ).toHaveLength(2);
  expect(location.hash).toBe("#personas");
});

it("046 预选目标而非首项，取消 042 编辑返回原详情", async () => {
  await detail();
  await userEvent.click(screen.getByText("定制导航"));
  await screen.findByText("使用默认导航");
  expect(screen.getByRole("combobox", { name: "Persona" })).toHaveValue(SQE.id);
  await userEvent.click(screen.getByText("取消"));
  await screen.findByText("定制导航");
});

it("现代会话复核失败时不再用上次的管理员身份打开导航", async () => {
  history.replaceState(null, "", "#navigation");
  let reads = 0;
  const calls = stubShellApi(session, {
    "GET /bff/v1/shell/session": () =>
      ++reads === 1
        ? { body: shellSession(session) }
        : { status: 503, body: {} },
    "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE] } }),
  });
  await openShell();
  await screen.findByText(/无法核实权限/);
  expect(calls.some((c) => c.path === "/bff/v1/shell/personas")).toBe(false);
});

it("同账号重新登录后丢弃 047 子层及 046 返回记录", async () => {
  await detail();
  await userEvent.click(screen.getByText(user.name));
  await screen.findByText("本人有权读取的成员简介", {}, { timeout: 8000 });
  session.loginInstance = "b".repeat(64);
  try {
    fireEvent.focus(window);
    await waitFor(() => expect(location.hash).toBe(""));
    expect(screen.queryByText("本人有权读取的成员简介")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByText("定制导航")).toBeNull();
  } finally {
    session.loginInstance = "a".repeat(64);
  }
});

it("048 独立面板隐藏设置导航，切标签不预取个人资料", async () => {
  history.replaceState(null, "", "#assets");
  const calls = stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({
      body: { personal: "visible", assets: "visible" },
    }),
    "GET /bff/v1/my-data/stats": () => ({
      body: { total: 0, database: 0, table: 0 },
    }),
    "POST /bff/v1/my-data/search": () => ({
      body: {
        items: [],
        issues: [],
        overflow: false,
        more: false,
        pageState: "end",
      },
    }),
  });
  await openShell();
  await screen.findByText("暂无记录", {}, { timeout: 8000 });
  expect(screen.queryByRole("navigation", { name: "设置分区" })).toBeNull();
  await userEvent.click(screen.getByRole("tab", { name: "关注" }));
  await waitFor(() =>
    expect(
      calls.filter((c) => c.path.endsWith("/my-data/search")),
    ).toHaveLength(2),
  );
  expect(calls.some((c) => c.path.endsWith("/settings/profile"))).toBe(false);
});

async function chooseWithProfile() {
  history.replaceState(null, "", "#profile");
  const identity = {
    ...session,
    personas: [QE, SQE],
    currentPersona: { state: "selected" as const, persona: QE },
  };
  let attempt = 0;
  const calls = stubShellApi(identity, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    "GET /bff/v1/settings/profile": () => ({
      body: {
        core: {
          status: "ready",
          preferredName: "首选测试名",
          description: "资料正文",
          contactEmail: null,
          canEditDescription: false,
        },
        affiliations: {
          status: "ready",
          teams: [{ id: user.id, name: "测试组" }],
          domains: [{ id: user.id, name: "测试域" }],
        },
        personalDefault: { status: "ready", persona: QE },
      },
    }),
    "GET /bff/v1/custom-properties/me/values": () =>
      ++attempt === 1
        ? {
            status: 503,
            body: { code: "upstream.unavailable", message: "暂不可用" },
          }
        : { body: { items: [] } },
    "PUT /bff/v1/shell/persona": () => ({
      body: {
        currentPersona: { state: "selected", persona: SQE },
        navigation: DEFAULT_NAV,
        savedAsDefault: false,
        notSavedReason: "write_failed",
      },
    }),
  });
  await openShell();
  await waitFor(() => expect(attempt).toBe(1), { timeout: 8000 });
  for (const text of [
    "资料正文",
    "首选测试名",
    "未提供联系邮箱",
    "测试组",
    "测试域",
  ])
    expect(screen.getByText(text)).toBeVisible();
  expect(screen.queryByRole("textbox")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: SQE.name }));
  await screen.findByText(/默认 Persona 保存失败/);
  expect(
    calls.filter((c) => c.path.endsWith("/settings/profile")),
  ).toHaveLength(2);
  expect(screen.getByText("默认用户角色").nextElementSibling).toHaveTextContent(
    QE.name,
  );
  return identity;
}
it("049 个人插槽在切换 Persona 后与资料共同重读", async () => {
  await chooseWithProfile();
  await screen.findByText("暂无自定义属性");
});
it("同账号新登录不继承旧 Persona 通知", async () => {
  const identity = await chooseWithProfile();
  identity.loginInstance = "b".repeat(64);
  fireEvent.focus(window);
  await waitFor(() => expect(location.hash).toBe(""));
  expect(screen.queryByText(/默认 Persona 保存失败/)).toBeNull();
});

it("简介读回确认后 049 插槽重读，未改简介不能提交", async () => {
  history.replaceState(null, "", "#profile");
  let description = "原简介";
  let count = 0;
  stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    "GET /bff/v1/settings/profile": () => ({
      body: {
        core: {
          status: "ready",
          description,
          preferredName: null,
          contactEmail: null,
          canEditDescription: true,
        },
        affiliations: { status: "ready", teams: [], domains: [] },
        personalDefault: { status: "failed" },
      },
    }),
    "GET /bff/v1/custom-properties/me/values": () => ({
      body:
        ++count === 1
          ? { items: [] }
          : { items: [], unavailable: "configuration" },
    }),
    "PATCH /bff/v1/settings/profile/bio": () => {
      description = "已改";
      return { body: { description, outcome: { status: "completed" } } };
    },
  });
  await openShell();
  await screen.findByText("暂无自定义属性", {}, { timeout: 8000 });
  expect(screen.getByText(/默认用户角色读取失败/)).toBeVisible();
  await userEvent.click(screen.getByText("编辑简介"));
  const save = screen.getByRole("button", { name: "保存" });
  expect(save).toBeDisabled();
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "已改" } });
  await userEvent.click(save);
  await screen.findByText("已改");
  await screen.findByText("自定义属性尚未配置");
});

it.each(["确认保存", "仅切换", "切换失败"])(
  "重名 Persona %s 后重读本人默认，恢复窗口再取系统回退",
  async (mode) => {
    history.replaceState(null, "", "#profile");
    const first = {
      ...QE,
      name: "质量",
      fixedName: QE.fqn,
      disambiguate: true,
    };
    const second = {
      ...SQE,
      name: "质量",
      fixedName: SQE.fqn,
      disambiguate: true,
    };
    let personal: typeof first | null = first;
    let reads = 0;
    const calls = stubShellApi(
      {
        ...session,
        personas: [first, second],
        currentPersona: { state: "selected", persona: first },
      },
      {
        "GET /bff/v1/settings/access": () => ({
          body: { personal: "visible" },
        }),
        "GET /bff/v1/settings/profile": () => {
          reads++;
          return {
            body: {
              core: {
                status: "ready",
                description: "简介",
                canEditDescription: false,
              },
              affiliations: { status: "ready", teams: [], domains: [] },
              personalDefault: { status: "ready", persona: personal },
            },
          };
        },
        "PUT /bff/v1/shell/persona": () => {
          if (mode === "切换失败")
            return {
              status: 503,
              body: { code: "shell.failed", message: "切换未生效" },
            };
          if (mode === "确认保存") personal = second;
          return {
            body: {
              currentPersona: { state: "selected", persona: second },
              navigation: DEFAULT_NAV,
              savedAsDefault: mode === "确认保存",
            },
          };
        },
      },
    );
    await openShell();
    const label = (p: typeof first) => "质量（" + p.fixedName + "）";
    expect(
      (await screen.findByText("默认用户角色")).nextElementSibling,
    ).toHaveTextContent(label(first));
    expect(screen.getByRole("button", { name: label(first) })).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: label(second) }));
    await waitFor(() => expect(reads).toBe(2));
    expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
      action: "select",
      personaId: second.id,
    });
    expect(
      (await screen.findByText("默认用户角色")).nextElementSibling,
    ).toHaveTextContent(label(mode === "确认保存" ? second : first));
    expect(location.hash).toBe("#profile");
    const toast = mode === "切换失败" ? /切换未生效/ : /已切换/;
    const result = await screen.findByText(toast);
    if (mode === "确认保存") expect(result).toHaveTextContent("默认");
    else expect(result).not.toHaveTextContent("默认");
    personal = null;
    fireEvent.focus(window);
    await waitFor(() =>
      expect(
        screen.getByText("默认用户角色").nextElementSibling,
      ).toHaveTextContent("未设置"),
    );
    expect(reads).toBe(3);
  },
);

it.each(["打开", "重新聚焦"])(
  "%s 核权期间撤回持有后只显示最新名单与本人默认",
  async (when) => {
    history.replaceState(null, "", "#profile");
    const identity = {
      ...session,
      personas: [QE, SQE],
      currentPersona: { state: "selected" as const, persona: QE },
    };
    let revoked = when === "打开";
    const calls = stubShellApi(identity, {
      "GET /bff/v1/settings/access": () => {
        if (revoked) {
          identity.personas = [SQE];
          identity.currentPersona.persona = SQE;
        }
        return { body: { personal: "visible" } };
      },
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description: "资料",
            canEditDescription: false,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "ready", persona: revoked ? null : QE },
        },
      }),
      "GET /bff/v1/custom-properties/me/values": () => ({
        body: { items: [] },
      }),
    });
    await openShell();
    if (!revoked) {
      expect(
        (await screen.findByText("默认用户角色")).nextElementSibling,
      ).toHaveTextContent(QE.name);
      revoked = true;
      fireEvent.focus(window);
    }
    await waitFor(() =>
      expect(
        screen.getByText("默认用户角色").nextElementSibling,
      ).toHaveTextContent("未设置"),
    );
    expect(screen.queryByRole("button", { name: QE.name })).toBeNull();
    expect(screen.getByRole("button", { name: SQE.name })).toBeEnabled();
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
  },
);

it("同一登录收回织境管理员后再次授权立即恢复独立导航，仍无个人空间", async () => {
  history.replaceState(null, "", "#navigation");
  const identity = { ...session, isAdmin: false };
  const calls = stubShellApi(identity, {
    "GET /bff/v1/settings/access": () => ({
      body: {
        personal: "denied",
        navigation: identity.isAdmin ? "visible" : "denied",
      },
    }),
    "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE] } }),
    ["GET /bff/v1/shell/navigation/" + QE.id]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  await screen.findByText("无权访问此分区");
  identity.isAdmin = true;
  fireEvent.focus(window);
  await screen.findByText("使用默认导航");
  identity.isAdmin = false;
  fireEvent.focus(window);
  await screen.findByText("无权访问此分区");
  expect(screen.queryByRole("combobox", { name: "Persona" })).toBeNull();
  expect(calls.filter((c) => c.path.endsWith("/shell/personas"))).toHaveLength(
    1,
  );
  expect(calls.some((c) => c.path.includes("/settings/profile"))).toBe(false);
});

it("外壳复核 401 退出设置并重新核实身份，不把过期当普通失败", async () => {
  history.replaceState(null, "", "#preferences");
  let expired = false;
  const calls = stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    "GET /bff/v1/shell/session": () =>
      expired
        ? { status: 401, body: { code: "auth.invalid_token" } }
        : { body: shellSession(session) },
  });
  await openShell();
  await screen.findByRole("switch");
  expired = true;
  fireEvent.focus(window);
  await waitFor(() => expect(location.hash).toBe(""));
  expect(screen.queryByRole("switch")).toBeNull();
  await waitFor(() =>
    expect(calls.filter((c) => c.path === "/bff/v1/me").length).toBeGreaterThan(
      1,
    ),
  );
});

it("重取持有后要求首次选择时先销毁旧设置层，稍后再进入原分区", async () => {
  history.replaceState(null, "", "#preferences");
  const identity = shellSession(session);
  stubShellApi(identity, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    "PUT /bff/v1/shell/persona": () => {
      identity.currentPersona = { state: "unselected", needsChoice: false };
      return {
        body: {
          currentPersona: identity.currentPersona,
          navigation: DEFAULT_NAV,
          savedAsDefault: false,
        },
      };
    },
  });
  await openShell();
  await screen.findByRole("switch");
  identity.personas = [QE, SQE];
  identity.currentPersona = { state: "unselected", needsChoice: true };
  fireEvent.focus(window);
  await screen.findByRole("dialog", { name: "选择你的 Persona" });
  expect(screen.queryByRole("dialog", { name: "设置" })).toBeNull();
  await userEvent.keyboard("{Escape}");
  await userEvent.click(screen.getByRole("button", { name: "稍后" }));
  expect(await screen.findByRole("switch")).toBeEnabled();
});

for (const tab of ["owned", "following"] as const) {
  it.each(["clear", "incomplete", "denied", "changed", "expired"])(
    "048 " + tab + " 清除领域 %s 时核实读回和会话",
    async (mode) => {
      const replace = vi.spyOn(browser, "replace").mockImplementation(() => {});
      history.replaceState(null, "", "/home?tab=kept#assets");
      const old = { name: "原域", fqn: "old" };
      const calls = stubShellApi(
        { ...session, currentDomain: old },
        {
          "GET /bff/v1/settings/access": () => ({
            body: { personal: "visible", assets: "visible" },
          }),
          "GET /bff/v1/my-data/stats": () => ({
            body: { total: 0, database: 0, table: 0 },
          }),
          "POST /bff/v1/my-data/search": () => ({
            body: {
              items: [],
              issues: [],
              overflow: false,
              more: false,
              pageState: "end",
            },
          }),
          "GET /bff/v1/shell/domains": () => ({ body: { domains: [old] } }),
          "PUT /bff/v1/shell/domain": () => {
            if (mode === "clear") return { body: { currentDomain: null } };
            if (mode === "incomplete") return { body: {} };
            return {
              status: mode === "changed" ? 409 : mode === "expired" ? 401 : 403,
              body: {
                code:
                  mode === "changed"
                    ? "settings.session_changed"
                    : "auth.denied",
                message: "拒绝切域",
                trace_id: "id",
              },
            };
          },
        },
      );
      await openShell();
      await screen.findByText("暂无记录", {}, { timeout: 8000 });
      if (tab === "following")
        await userEvent.click(screen.getByRole("tab", { name: "关注" }));
      const box = screen.getByRole("searchbox", { name: "搜索资产" });
      fireEvent.change(box, { target: { value: "检索条件" } });
      await userEvent.click(screen.getByRole("button", { name: "old" }));
      const all = await screen.findByRole("treeitem", { name: /全部领域/ });
      expect(screen.getByRole("button", { name: "应用" })).toBeDisabled();
      await userEvent.click(all);
      await userEvent.click(screen.getByRole("button", { name: "应用" }));
      if (mode === "clear") {
        await waitFor(() =>
          expect(replace).toHaveBeenCalledWith("/home?tab=kept"),
        );
        expect(
          JSON.parse(sessionStorage.getItem("settings.assetResume")!).filters,
        ).toEqual({ tab, keyword: "检索条件" });
      } else {
        if (mode === "changed" || mode === "expired") {
          await waitFor(() => expect(location.hash).toBe(""));
          expect(screen.queryByRole("searchbox")).toBeNull();
        } else {
          await screen.findByText(
            mode === "incomplete" ? "领域切换未确认" : "拒绝切域",
          );
          expect(box).toHaveValue("检索条件");
          expect(screen.getByRole("button", { name: "old" })).toBeEnabled();
        }
        expect(sessionStorage.getItem("settings.assetResume")).toBeNull();
        expect(replace).not.toHaveBeenCalled();
      }
      expect(
        calls.filter((c) => c.method === "PUT").map((c) => c.body),
      ).toEqual([
        { domainFqn: null, expectedLoginInstance: session.loginInstance },
      ]);
    },
  );
}

it.each(["success", "denied", "expired"])(
  "资料切换 Persona 的 %s 迟到响应不影响新分区",
  async (mode) => {
    history.replaceState(null, "", "#profile");
    const calls = stubShellApi(
      {
        ...session,
        personas: [QE, SQE],
        currentPersona: { state: "selected", persona: QE },
      },
      {
        "GET /bff/v1/settings/access": () => ({
          body: { personal: "visible" },
        }),
        "GET /bff/v1/settings/profile": () => ({
          body: {
            core: { status: "ready", canEditDescription: false },
            affiliations: { status: "ready", teams: [], domains: [] },
            personalDefault: { status: "ready", persona: QE },
          },
        }),
        "GET /bff/v1/custom-properties/me/values": () => ({
          body: { items: [] },
        }),
      },
    );
    await openShell();
    await screen.findByText("默认用户角色");
    const original = window.fetch;
    let finish!: (r: Response) => void;
    const pending = new Promise<Response>((resolve) => {
      finish = resolve;
    });
    vi.stubGlobal("fetch", (r: Request) =>
      r.method === "PUT" ? pending : original(r),
    );
    await userEvent.click(screen.getByRole("button", { name: SQE.name }));
    expect(screen.getByRole("button", { name: SQE.name })).toBeDisabled();
    history.replaceState(null, "", "#preferences");
    fireEvent(window, new HashChangeEvent("hashchange"));
    await screen.findByRole("switch");
    finish(
      mode === "success"
        ? Response.json({
            currentPersona: { state: "selected", persona: SQE },
            navigation: DEFAULT_NAV,
            savedAsDefault: true,
          })
        : Response.json(
            { code: "auth.denied", message: "旧选择被拒绝" },
            { status: mode === "expired" ? 401 : 403 },
          ),
    );
    await userEvent.tab();
    expect(screen.queryByText(/已切换|旧选择被拒绝/)).toBeNull();
    expect(location.hash).toBe("#preferences");
    expect(
      calls.filter((c) => c.path.endsWith("/settings/profile")),
    ).toHaveLength(1);
  },
);

it("过期的准入 401 不得关闭后续已核权页面", async () => {
  history.replaceState(null, "", "#preferences");
  stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
  });
  await openShell();
  await screen.findByRole("switch");
  const original = window.fetch;
  let finish!: (r: Response) => void;
  const pending = new Promise<Response>((resolve) => {
    finish = resolve;
  });
  const stale = vi.fn(() => pending);
  vi.stubGlobal("fetch", (r: Request) =>
    r.url.endsWith("/settings/access") ? stale() : original(r),
  );
  fireEvent.focus(window);
  await waitFor(() => expect(stale).toHaveBeenCalled());
  vi.stubGlobal("fetch", original);
  history.replaceState(null, "", "#preferences");
  fireEvent(window, new HashChangeEvent("hashchange"));
  await screen.findByRole("switch");
  finish(Response.json({ code: "auth.invalid_token" }, { status: 401 }));
  await userEvent.tab();
  expect(location.hash).toBe("#preferences");
  expect(screen.getByRole("switch")).toBeVisible();
});

it("已失去持有的旧默认不能从资料引用重新出现", async () => {
  history.replaceState(null, "", "#profile");
  stubShellApi(
    {
      ...session,
      personas: [SQE],
      currentPersona: { state: "selected", persona: SQE },
    },
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: { status: "ready", canEditDescription: false },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "ready", persona: QE },
        },
      }),
      "GET /bff/v1/custom-properties/me/values": () => ({
        body: { items: [] },
      }),
    },
  );
  await openShell();
  expect(
    (await screen.findByText("默认用户角色")).nextElementSibling,
  ).toHaveTextContent("未设置");
  expect(screen.queryByRole("button", { name: QE.name })).toBeNull();
});

it.each(["资料", "菜单"])(
  "%s 从本人默认 A 切到系统默认 B 仅提示已切换，保留当前项与重名判定",
  async (entry) => {
    history.replaceState(null, "", "#profile");
    const first = {
      ...QE,
      name: "重名",
      fixedName: QE.fqn,
      disambiguate: true,
    };
    const second = {
      ...SQE,
      name: "重名",
      fixedName: SQE.fqn,
      disambiguate: true,
    };
    let switched = false;
    stubShellApi(session, {
      "GET /bff/v1/shell/session": () => ({
        body: shellSession({
          ...session,
          personas: [first, second],
          currentPersona: {
            state: "selected",
            persona: switched ? second : first,
          },
        }),
      }),
      "GET /bff/v1/settings/access": () => ({
        body: { personal: "visible" },
      }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: { status: "ready", canEditDescription: false },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: {
            status: "ready",
            persona: switched ? null : first,
          },
        },
      }),
      "GET /bff/v1/custom-properties/me/values": () => ({
        body: { items: [] },
      }),
      "PUT /bff/v1/shell/persona": () => {
        switched = true;
        return {
          body: {
            currentPersona: { state: "selected", persona: second },
            navigation: DEFAULT_NAV,
            savedAsDefault: false,
            notSavedReason: "not_persisted",
          },
        };
      },
    });
    await openShell();
    const name = "重名（" + second.fixedName + "）";
    expect(
      (await screen.findByText("默认用户角色")).nextElementSibling,
    ).toHaveTextContent("重名（" + first.fixedName + "）");
    if (entry === "菜单") {
      await userEvent.keyboard("{Escape}");
      await userEvent.click(screen.getByLabelText(/当前账号：/));
      await userEvent.click(
        screen.getByRole("menuitem", { name: /当前 Persona/ }),
      );
      await userEvent.click(screen.getByRole("menuitemradio", { name }));
      expect(await screen.findByText("已切换", { exact: true })).toBeVisible();
      await userEvent.click(screen.getByLabelText(/当前账号：/));
      await userEvent.click(screen.getByRole("menuitem", { name: /个人资料/ }));
    } else {
      await userEvent.click(await screen.findByRole("button", { name }));
    }
    expect(
      (await screen.findByText("默认用户角色")).nextElementSibling,
    ).toHaveTextContent("未设置");
    expect(screen.getByText("已切换", { exact: true })).toBeVisible();
    await userEvent.keyboard("{Escape}");
    await userEvent.click(screen.getByLabelText(/当前账号：/));
    expect(await screen.findByText(name)).toBeVisible();
  },
);
