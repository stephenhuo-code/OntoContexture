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
);
