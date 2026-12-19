import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { PersonaForm } from "../PersonaForm";
import type { UserRef } from "../../members";

const user: UserRef = { id: "a", type: "user", name: "alice" };
const capture = vi.hoisted(() => vi.fn());
vi.mock("../../members", () => ({
  MemberCandidateList: ({
    epoch,
    signal,
    onChange,
    onReadyChange,
  }: {
    epoch?: number;
    signal?: AbortSignal;
    onChange: (users: UserRef[]) => void;
    onReadyChange: (ready: boolean) => void;
  }) => {
    capture(epoch, signal);
    return (
      <>
        <button type="button" onClick={() => onReadyChange(true)}>
          核实当前页
        </button>
        <button type="button" onClick={() => onChange([user])}>
          选中成员
        </button>
        <button type="button" onClick={() => onReadyChange(false)}>
          切换候选页
        </button>
      </>
    );
  },
}));
afterEach(cleanup);
it.each(["create", "members"] as const)(
  "blocks %s while the candidate page is unverified without discarding selections",
  (kind) => {
    const write = vi.fn(() => new Promise<never>(() => {}));
    const mode =
      kind === "members"
        ? {
            kind,
            persona: {
              id: "p",
              type: "persona" as const,
              displayName: null,
              nameCollision: false,
              description: null,
              systemDefault: false,
              name: "fixed",
              baseline: "v",
              canManageMembers: true,
              canEdit: false,
              directMembers: [],
              directCount: 0,
            },
          }
        : { kind };
    const signal = new AbortController().signal;
    render(
      <PersonaForm
        {...mode}
        actions={{ write, refresh: vi.fn() }}
        canChoose
        signal={signal}
        epoch={1}
        cancel={vi.fn()}
        reload={vi.fn()}
        done={vi.fn()}
      />,
    );
    expect(capture.mock.lastCall?.[0]).toBe(1);
    expect(capture.mock.lastCall?.[1]).toBe(signal);
    const submit = screen.getByText(kind === "members" ? "保存" : "创建");
    if (kind === "create") {
      fireEvent.change(screen.getByLabelText("名称（必填）"), {
        target: { value: "A" },
      });
      expect(submit).toBeEnabled();
    }
    fireEvent.click(screen.getByText("核实当前页"));
    fireEvent.click(screen.getByText("选中成员"));
    expect(submit).toBeEnabled();
    fireEvent.click(screen.getByText("切换候选页"));
    expect(submit).toBeDisabled();
    fireEvent.submit(screen.getByRole("dialog"));
    expect(write).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("核实当前页"));
    fireEvent.click(submit);
    expect(write).toHaveBeenCalledOnce();
    expect(write).toHaveBeenCalledWith(
      expect.objectContaining({
        body: expect.objectContaining({
          [kind === "members" ? "add" : "directMembers"]: [
            { type: "user", id: "a" },
          ],
        }),
      }),
      expect.any(AbortSignal),
    );
  },
);
