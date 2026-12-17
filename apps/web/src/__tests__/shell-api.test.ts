// 042 外壳接口客户端：同源调用 /bff/v1/shell/*，保留错误码、状态与 trace_id
import { afterEach, expect, it, vi } from "vitest";
import {
  loadShellSession,
  loadTaskCount,
  loadDomains,
  choosePersona,
  applyDomain,
  loadNavigation,
  saveNavigation,
} from "../shell/api";

afterEach(() => vi.unstubAllGlobals());

function reply(body: unknown, status = 200) {
  const fn = vi.fn(
    async (_r: Request) => new Response(JSON.stringify(body), { status }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}
const sent = (fn: ReturnType<typeof reply>) =>
  fn.mock.calls[0]?.[0] as unknown as Request;

const session = {
  user: { tenant_id: "local", user_id: "u", display_name: "U", roles: [] },
  isAdmin: false,
  personas: [],
  currentPersona: { state: "none" },
  currentDomain: null,
  navigation: { source: "default", items: [] },
  permissions: {},
};

it("会话初始化同源 GET 且不缓存", async () => {
  const fn = reply(session);
  expect(await loadShellSession()).toEqual(session);
  expect(new URL(sent(fn).url).pathname).toBe("/bff/v1/shell/session");
  expect(sent(fn).method).toBe("GET");
  expect(sent(fn).cache).toBe("no-store");
});

it("选择 Persona 与稍后", async () => {
  const fn = reply({
    currentPersona: { state: "none" },
    savedAsDefault: false,
    navigation: session.navigation,
  });
  await choosePersona({ action: "select", personaId: "p" });
  expect(sent(fn).method).toBe("PUT");
  expect(new URL(sent(fn).url).pathname).toBe("/bff/v1/shell/persona");
  expect(await sent(fn).json()).toEqual({ action: "select", personaId: "p" });
});

it("领域列表、应用领域、待办数、导航读写走对应路径", async () => {
  let fn = reply({ domains: [] });
  expect(await loadDomains()).toEqual([]);
  expect(new URL(sent(fn).url).pathname).toBe("/bff/v1/shell/domains");
  fn = reply({ currentDomain: null });
  expect(await applyDomain(null)).toBeNull();
  expect(await sent(fn).json()).toEqual({ domainFqn: null });
  fn = reply({ open: 128 });
  expect(await loadTaskCount()).toBe(128);
  fn = reply({ source: "default", items: [] });
  await loadNavigation("p1");
  expect(new URL(sent(fn).url).pathname).toBe("/bff/v1/shell/navigation/p1");
  fn = reply({
    outcome: { status: "completed" },
    navigation: { source: "persona", items: [] },
  });
  await saveNavigation("p1", [{ id: "home", isHidden: false }]);
  expect(sent(fn).method).toBe("PUT");
  expect(await sent(fn).json()).toEqual({
    items: [{ id: "home", isHidden: false }],
  });
});

it.each([401, 403, 409, 422, 502])(
  "保留 HTTP %s 与错误码、trace_id",
  async (status) => {
    reply(
      {
        code: "shell.persona_not_held",
        message: "m",
        trace_id: "t",
        details: { personas: [] },
      },
      status,
    );
    await expect(loadShellSession()).rejects.toMatchObject({
      status,
      error: { code: "shell.persona_not_held", trace_id: "t" },
    });
  },
);

it("网络失败状态为 0", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw Error("offline");
    }),
  );
  await expect(loadTaskCount()).rejects.toMatchObject({ status: 0 });
});
