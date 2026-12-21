import { useMemo } from "react";
import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import { shellSession, QE, SQE } from "../../../__tests__/shell-fixtures";
import { stubShellApi, openShell } from "../../../__tests__/shell-test-utils";
import {
  MemberCandidateList,
  MemberDirectory,
  MemberDetailDialog,
} from "../../../features/members";
import {
  createPersonasAdapter,
  type PersonaActions,
} from "../../../features/personas";
import { useShellSession } from "../../ShellSessionProvider";
import * as batch from "../batch";
import type { SectionContext } from "../registry";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

it.each(["正常", "换人", "撤权"])(
  "046 移除直接成员后活动候选、名单、详情和本人持有重取 · %s",
  async (mode) => {
    const user = {
      id: "33333333-3333-4333-8333-333333333333",
      type: "user",
      name: "user",
    };
    const persona = {
      id: SQE.id,
      name: SQE.fqn,
      displayName: SQE.name,
      nameCollision: false,
    };
    const steps: string[] = [];
    let changed = false;
    const write: PersonaActions["write"] = vi.fn(async () => {
      changed = true;
      return {
        id: SQE.id,
        verification: "verified" as const,
        outcome: { status: "completed" as const },
      };
    });
    function Section(ctx: SectionContext) {
      const { session } = useShellSession();
      const Adapter = useMemo(
        () =>
          createPersonasAdapter({
            write,
            refresh: async (signal) => ctx.refreshPersonas!(signal),
          }),
        [ctx.epoch],
      );
      const scope = { signal: ctx.signal, epoch: ctx.epoch };
      return (
        <>
          <output data-testid="held">
            {session.personas.map((p) => p.id).join()}
          </output>
          <Adapter {...ctx} />
          {ctx.target.section === "personas" && ctx.target.personaId && (
            <>
              <div data-testid="candidate">
                <MemberCandidateList
                  {...scope}
                  selected={[]}
                  onChange={vi.fn()}
                />
              </div>
              <div data-testid="directory">
                <MemberDirectory {...scope} openMember={ctx.openMember} />
              </div>
              <MemberDetailDialog
                {...scope}
                userId={user.id}
                onClose={vi.fn()}
              />
            </>
          )}
        </>
      );
    }
    const register = batch.registerBatch;
    vi.spyOn(batch, "registerBatch").mockImplementation((entries) =>
      register({
        ...entries,
        personas: async () => ({ PersonasAdapter: Section }),
      }),
    );
    history.replaceState(null, "", "#personas");
    stubShellApi(
      {},
      {
        "GET /bff/v1/shell/session": () => {
          if (changed) steps.push("shell");
          return {
            body: shellSession({
              isAdmin: true,
              loginInstance: (changed && mode === "换人" ? "b" : "a").repeat(
                64,
              ),
              personas: changed ? [QE] : [QE, SQE],
              currentPersona: { state: "selected", persona: QE },
            }),
          };
        },
        "GET /bff/v1/settings/access": () => {
          if (changed) steps.push("access");
          return {
            body: {
              personal: "visible",
              personas: changed && mode === "撤权" ? "denied" : "visible",
              memberUsers: "visible",
            },
          };
        },
        "GET /bff/v1/personas": () => ({
          body: {
            items: [{ ...persona, directCount: 1 }],
            canCreate: false,
            canCreateWithMembers: false,
          },
        }),
        ["GET /bff/v1/personas/" + SQE.id]: () => {
          if (changed) steps.push("roster");
          return {
            body: {
              ...persona,
              baseline: "v",
              canManageMembers: true,
              directMembers: changed ? [] : [user],
              directCount: changed ? 0 : 1,
            },
          };
        },
        "GET /bff/v1/members/users": () => {
          if (changed) steps.push("list");
          return {
            body: {
              items: [
                {
                  user: {
                    ...user,
                    displayName: changed ? "新成员投影" : "旧成员投影",
                  },
                },
              ],
            },
          };
        },
        ["GET /bff/v1/members/users/" + user.id]: () => {
          if (changed) steps.push("detail");
          return {
            body: {
              user,
              description: changed ? "重读详情" : "初始详情",
              roles: { state: "denied" },
              teams: { state: "denied" },
              personas: {
                state: "ready",
                value: { direct: changed ? [] : [persona], inherited: [] },
              },
            },
          };
        },
      },
    );
    await openShell();
    fireEvent.click(await screen.findByText(SQE.fqn, {}, { timeout: 8000 }));
    await screen.findByText("初始详情");
    fireEvent.click(await screen.findByText("管理成员"));
    fireEvent.click(await screen.findByRole("checkbox", { checked: true }));
    fireEvent.click(screen.getByText("保存"));
    if (mode === "正常") {
      await screen.findByText("暂无直接成员");
      expect(screen.getByTestId("held").textContent).toBe(QE.id);
      for (const region of ["candidate", "directory"])
        expect(
          within(screen.getByTestId(region)).getByText("新成员投影"),
        ).toBeVisible();
      expect(screen.getByText("重读详情")).toBeVisible();
      expect(steps.slice(3)).toEqual(["shell", "access", "shell", "roster"]);
    } else {
      if (mode === "换人")
        await vi.waitFor(() => expect(screen.queryByTestId("held")).toBeNull());
      else await screen.findByText("无权访问此分区");
      expect(steps).not.toContain("roster");
      expect(screen.queryByText("重读详情")).toBeNull();
    }
    expect(steps.slice(0, 3).sort()).toEqual(["detail", "list", "list"]);
    expect(write).toHaveBeenCalledExactlyOnceWith(
      {
        kind: "members",
        id: SQE.id,
        body: {
          baseline: "v",
          add: [],
          remove: [{ type: "user", id: user.id }],
        },
      },
      expect.any(AbortSignal),
    );
  },
);
