import { act, renderHook, fireEvent } from "@testing-library/react";
import { useCollapse } from "../../useCollapse";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { it, afterEach, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
  localStorage.clear();
});
it("偏好仅有紧凑侧栏，存储拒绝说明当前页面生效", async () => {
  history.replaceState(null, "", "#preferences");
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    },
  );
  await openShell();
  const toggle = await screen.findByRole("switch");
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw Error();
  });
  await userEvent.click(toggle);
  expect(toggle).toBeChecked();
  expect(screen.getByText(/当前页面生效/)).toBeVisible();
});

it("紧凑首次为图标，手动导航临时展开，跨模块及断点重算", () => {
  vi.stubGlobal("innerWidth", 1200);
  const { result, rerender } = renderHook(
    ({ id, sub }) => useCollapse(id, sub, true),
    { initialProps: { id: "home", sub: false } },
  );
  expect(result.current.layout).toEqual({ main: "rail", sub: "absent" });
  act(() => result.current.activate({ id: "home" }));
  expect(result.current.layout.main).toBe("expanded");
  rerender({ id: "explore", sub: true });
  expect(result.current.layout).toEqual({ main: "rail", sub: "expanded" });
  vi.stubGlobal("innerWidth", 850);
  fireEvent(window, new Event("resize"));
  expect(result.current.layout).toEqual({ main: "rail", sub: "rail" });
  vi.stubGlobal("innerWidth", 851);
  fireEvent(window, new Event("resize"));
  expect(result.current.layout).toEqual({ main: "rail", sub: "expanded" });
  rerender({ id: "home", sub: false });
  expect(result.current.layout).toEqual({ main: "rail", sub: "absent" });
});
