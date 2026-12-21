import {
  fireEvent,
  render,
  screen,
  cleanup,
  waitFor,
} from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import { PersonasAdapter, personaLabel } from "../index";

vi.mock("../../../shell/settings/SettingsHost", () => ({
  useCapabilities: () => ({ memberUsers: "visible" }),
}));
const session = { isAdmin: false };
vi.mock("../../../shell/ShellSessionProvider", () => ({
  useShellSession: () => ({ session }),
}));
const item = {
  type: "persona",
  id: "id1",
  displayName: "同名",
  name: "Fixed",
  description: "说明",
  directCount: null,
  systemDefault: true,
  nameCollision: true,
};
const page = { items: [item], canCreate: false, canCreateWithMembers: false };
function host() {
  return {
    epoch: 1,
    signal: new AbortController().signal,
    target: { section: "personas", personaId: undefined as string | undefined },
    open: vi.fn(),
    back: vi.fn(),
    openMember: vi.fn(),
    remember: vi.fn(),
  };
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  session.isAdmin = false;
});
it("uses the same collision rule for management, 047 and legacy references", () => {
  expect(personaLabel(item)).toBe("同名（Fixed）");
  expect(
    personaLabel({ name: "Fixed", displayName: "同名", disambiguate: true }),
  ).toBe("同名（Fixed）");
  expect(
    personaLabel({ name: "同名", fixedName: "Fixed", disambiguate: true }),
  ).toBe("同名（Fixed）");
  expect(
    personaLabel({ name: "same", displayName: "same", nameCollision: true }),
  ).toBe("same");
  expect(personaLabel({ ...item, nameCollision: false })).toBe("同名");
});
it("keeps fixed names and unknown counts, retries the failed page without losing search", async () => {
  const props = host();
  let fail = true;
  vi.stubGlobal("fetch", async (req: Request) => {
    const params = new URL(req.url).searchParams;
    if (params.has("after"))
      return fail
        ? Response.json({}, { status: 502 })
        : Response.json({
            ...page,
            items: [{ ...item, name: "Second", id: "id2", directCount: 0 }],
          });
    return Response.json({ ...page, next: "next" });
  });
  render(<PersonasAdapter {...props} />);
  await screen.findByText("Fixed");
  expect(screen.getByText(/直接成员.*暂不可用/)).toBeVisible();
  expect(screen.getByRole("button", { name: "新建 Persona" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "下一页" }));
  await screen.findByRole("alert");
  fail = false;
  fireEvent.click(screen.getByRole("button", { name: "重试" }));
  fireEvent.click(await screen.findByText("Second"));
  expect(props.open).toHaveBeenCalledWith({
    section: "personas",
    personaId: "id2",
  });
  expect(props.remember).toHaveBeenCalled();
});
it("distinguishes empty results and clears filters", async () => {
  vi.stubGlobal("fetch", async () => Response.json({ ...page, items: [] }));
  render(<PersonasAdapter {...host()} />);
  await screen.findByText("暂无 Persona");
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "foo" } });
  await screen.findByText("未找到匹配的 Persona");
  fireEvent.click(screen.getByRole("button", { name: "清除搜索" }));
  await screen.findByText("暂无 Persona");
});
it("opens the shared member and only offers scoped navigation to dual admins", async () => {
  const props = host();
  props.target.personaId = "id1";
  vi.stubGlobal("fetch", async () =>
    Response.json({
      ...item,
      directCount: 1,
      directMembers: [{ type: "user", id: "uid", name: "bob" }],
    }),
  );
  const view = render(<PersonasAdapter {...props} />);
  fireEvent.click(await screen.findByText("bob"));
  expect(props.openMember).toHaveBeenCalledWith("uid");
  expect(screen.queryByText("定制导航")).toBeNull();
  session.isAdmin = true;
  view.rerender(<PersonasAdapter {...props} epoch={2} />);
  fireEvent.click(await screen.findByText("定制导航"));
  expect(props.open).toHaveBeenCalledWith({
    section: "navigation",
    personaId: "id1",
  });
  fireEvent.click(screen.getByText("全部 Persona"));
  expect(props.back).toHaveBeenCalledOnce();
});
it("removes stale identity data on epoch changes, including denied responses", async () => {
  const props = host();
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json(page))
    .mockResolvedValueOnce(Response.json({}, { status: 403 }));
  vi.stubGlobal("fetch", fetch);
  const view = render(<PersonasAdapter {...props} />);
  await screen.findByText("Fixed");
  view.rerender(<PersonasAdapter {...props} epoch={2} />);
  expect(screen.queryByText("Fixed")).toBeNull();
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("无权"),
  );
});

it("separates unavailable settings configuration from an empty result and retries", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json(
        { code: "settings.unconfigured", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(Response.json(page));
  vi.stubGlobal("fetch", fetch);
  render(<PersonasAdapter {...host()} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("尚未配置");
  expect(screen.queryByText("private")).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByText("Fixed");
});
it("returns focus to the originating direct member by ID", async () => {
  const props = host();
  props.target.personaId = "id1";
  vi.stubGlobal("fetch", async () =>
    Response.json({
      ...item,
      directMembers: [{ type: "user", id: "uid", name: "alice" }],
      directCount: 1,
    }),
  );
  render(<PersonasAdapter {...props} restored="uid" />);
  const trigger = await screen.findByRole("button", { name: /alice/ });
  expect(trigger).toHaveFocus();
  fireEvent.click(trigger);
  expect(props.remember).toHaveBeenCalledWith("uid");
  expect(props.openMember).toHaveBeenCalledWith("uid");
});
