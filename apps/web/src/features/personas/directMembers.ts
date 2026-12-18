import type { loadPersona } from "./api";
type Users = NonNullable<
  Awaited<ReturnType<typeof loadPersona>>["directMembers"]
>;
type Key = Pick<Users[number], "type" | "id">;
type Change = { add: Key[]; remove: Key[] };

// Both snapshots are full direct selections, never a filtered page of candidates.
export function directChanges(
  initial: readonly Key[] | null,
  selected: readonly Key[],
): Change | null {
  if (!initial) return null;
  const before = new Set(initial.map((u) => u.id));
  const after = new Set(selected.map((u) => u.id));
  if (initial.length !== before.size || selected.length !== after.size)
    return null;
  const difference = (left: Set<string>, right: Set<string>): Key[] =>
    Array.from(left)
      .filter((id) => !right.has(id))
      .map((id) => ({ type: "user", id }));
  const add = difference(after, before);
  const remove = difference(before, after);
  return add.length || remove.length ? { add, remove } : null;
}

// 047 owns detail subscriptions. Await reload before restoring the originating view.
export async function refreshMembers(
  invalidate: (epoch: number, userIds?: readonly string[]) => Promise<void>,
  epoch: number,
  changes: Change | null,
  verification: "verified" | "unverified" | "deferred",
) {
  if (verification !== "verified") return;
  const ids = changes && [...changes.add, ...changes.remove].map((u) => u.id);
  await invalidate(epoch, ids?.length ? ids : undefined);
}
