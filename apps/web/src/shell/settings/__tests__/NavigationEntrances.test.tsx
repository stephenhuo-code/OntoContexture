import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
import { QE, SQE, DEFAULT_NAV } from "../../../__tests__/shell-fixtures";
import type { NavigationItem } from "@contexture/ts-api";

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

for (const fromDetail of [true, false]) {
  it.each([
    "expiredList",
    "expiredRead",
    "expiredWrite",
    "expiredReread",
    "saved",
    "missing",
    "mismatch",
    "fallback",
    "timeout",
    "readDenied",
    "fallbackDenied",
    "writeDenied",
    "pending_approval",
    "in_progress",
    "unknown",
  ])((fromDetail ? "046 详情" : "042 独立入口") + " 导航 %s", async (mode) => {
    history.replaceState(null, "", fromDetail ? "#personas" : "#navigation");
    const persona = {
      id: SQE.id,
      name: SQE.fqn,
      displayName: SQE.name,
      type: "persona",
      nameCollision: false,
      systemDefault: false,
      directCount: 0,
    };
    const path = "/bff/v1/shell/navigation/" + SQE.id;
    let saved: NavigationItem[] | undefined;
    const expired = {
      status: 401,
      body: { code: "auth.invalid_token", message: "需要重新登录" },
    };
    const denied = {
      status: 403,
      body: { code: "auth.om_forbidden", message: "目标拒绝" },
    };
    const calls = stubShellApi(
      { isAdmin: true, loginInstance: "c".repeat(64) },
      {
        "GET /bff/v1/settings/access": () => ({
          body: {
            personal: fromDetail ? "visible" : "denied",
            navigation: "visible",
            personas: fromDetail ? "visible" : "denied",
          },
        }),
        "GET /bff/v1/personas": () => ({
          body: {
            items: [persona],
            canCreate: false,
            canCreateWithMembers: false,
          },
        }),
        ["GET /bff/v1/personas/" + SQE.id]: () => ({
          body: { ...persona, directMembers: [] },
        }),
        "GET /bff/v1/shell/personas": () =>
          mode === "expiredList"
            ? expired
            : {
                body: { personas: fromDetail ? [QE, SQE] : [SQE] },
              },
        ["GET " + path]: () => {
          if (mode === "expiredRead" || (mode === "expiredReread" && saved))
            return expired;
          if (!saved) return { body: { ...DEFAULT_NAV, raw: [] } };
          if (mode === "readDenied") return denied;
          if (mode === "fallbackDenied")
            return {
              body: {
                ...DEFAULT_NAV,
                source: "fallback_error",
                error: denied.body,
                raw: [],
              },
            };
          if (mode === "timeout")
            return { status: 504, body: { code: "upstream.timeout" } };
          if (mode === "fallback")
            return {
              body: { ...DEFAULT_NAV, source: "fallback_error", raw: [] },
            };
          const raw =
            mode === "missing"
              ? []
              : mode === "mismatch"
                ? [...saved].reverse()
                : [...saved, { id: "om-only", isHidden: false }];
          return { body: { ...DEFAULT_NAV, source: "persona", raw } };
        },
        ["PUT " + path]: (body) => {
          if (mode === "expiredWrite") return expired;
          if (mode === "writeDenied") return denied;
          saved = (body as { items: NavigationItem[] }).items;
          const status = [
            "pending_approval",
            "in_progress",
            "unknown",
          ].includes(mode)
            ? mode
            : "completed";
          return { body: { outcome: { status }, navigation: DEFAULT_NAV } };
        },
      },
    );
    await openShell();
    if (fromDetail) {
      await userEvent.click(
        await screen.findByText(SQE.fqn, {}, { timeout: 8000 }),
      );
      await userEvent.click(await screen.findByText("定制导航"));
    }
    if (mode.startsWith("expired")) {
      if (mode === "expiredWrite" || mode === "expiredReread") {
        await screen.findByText("使用默认导航", {}, { timeout: 8000 });
        await userEvent.click(screen.getByRole("button", { name: "保存" }));
      }
      await waitFor(() => expect(location.hash).toBe(""));
      expect(document.querySelector("fieldset")).toBeNull();
      expect(screen.queryByText(/已保存。该 Persona/)).toBeNull();
      const requests = calls
        .filter((c) => c.path === path)
        .map((c) => c.method);
      expect(requests).toEqual(
        mode === "expiredList"
          ? []
          : mode === "expiredRead"
            ? ["GET"]
            : mode === "expiredWrite"
              ? ["GET", "PUT"]
              : ["GET", "PUT", "GET"],
      );
      return;
    }
    await screen.findByText("使用默认导航", {}, { timeout: 8000 });
    expect(screen.getByRole("combobox", { name: "Persona" })).toHaveValue(
      SQE.id,
    );
    await userEvent.click(screen.getByRole("button", { name: "保存" }));
    if (["saved", "pending_approval", "in_progress"].includes(mode)) {
      await screen.findByText(
        mode === "saved"
          ? /已保存。该 Persona/
          : mode === "pending_approval"
            ? /修改已提交，等待审批/
            : /正在后台处理/,
      );
      if (fromDetail) await screen.findByText("定制导航");
      else await waitFor(() => expect(location.hash).toBe(""));
    } else {
      await screen.findByText(mode === "writeDenied" ? /目标拒绝/ : /未确认/);
      expect(screen.queryByText(/已保存。该 Persona/)).toBeNull();
      if (["readDenied", "writeDenied", "fallbackDenied"].includes(mode))
        expect(screen.queryByRole("button", { name: "保存" })).toBeNull();
      if (mode === "readDenied" || mode === "fallbackDenied")
        expect(document.querySelector("fieldset")).toBeNull();
      else expect(document.querySelector("fieldset")).not.toBeNull();
    }
    const commands = calls.filter((c) => c.path.includes("/shell/navigation/"));
    expect(commands.map((c) => c.method)).toEqual(
      ["writeDenied", "pending_approval", "in_progress", "unknown"].includes(
        mode,
      )
        ? ["GET", "PUT"]
        : ["GET", "PUT", "GET"],
    );
    expect(commands.every((c) => c.path === path)).toBe(true);
    if (!fromDetail)
      expect(
        calls.some(
          (c) =>
            c.path.startsWith("/bff/v1/personas") ||
            c.path.includes("settings/profile"),
        ),
      ).toBe(false);
  });
}
