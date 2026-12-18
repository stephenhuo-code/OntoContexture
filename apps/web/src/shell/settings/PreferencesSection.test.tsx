import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { it, afterEach, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";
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
