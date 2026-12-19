import type { PersonaChoiceResult } from "@contexture/ts-api";
import { personaLabel } from "./label";

type Ref = Parameters<typeof personaLabel>[0] & { id: string };

// null means an authoritative empty value. undefined means the lookup failed.
export function personalDefault(
  personal: Ref | null | undefined,
  held: readonly Ref[],
  systemId: string | null | undefined,
): string {
  if (personal === undefined || systemId === undefined) return "读取失败";
  if (personal === null || personal.id === systemId) return "未设置";
  const current = held.find((row) => row.id === personal.id);
  if (!current) return "未设置";
  const text = current.displayName || current.name;
  const duplicate = held.some(
    (other) =>
      other.id !== current.id && (other.displayName || other.name) === text,
  );
  return personaLabel(
    duplicate ? { ...current, nameCollision: true } : current,
  );
}

export function switchFeedback(
  choice: Pick<PersonaChoiceResult, "savedAsDefault" | "notSavedReason"> | null,
): string {
  if (!choice) return "切换失败";
  if (choice.savedAsDefault) return "已切换，已保存个人默认";
  return choice.notSavedReason === "write_failed"
    ? "已切换，个人默认保存失败"
    : "已切换";
}

// Resolve a stale confirmation for display only. Never replay a write or reuse its baseline.
export function refreshConfirmation(
  target: Ref | null,
  latest: Ref | null | undefined,
) {
  if (latest === undefined) return { kind: "retry" } as const;
  if (!target || target.id === latest?.id)
    return { kind: "closed", current: latest } as const;
  return { kind: "confirm", current: latest, target } as const;
}
