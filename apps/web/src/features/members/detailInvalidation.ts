export type MemberScope = { epoch?: number; signal?: AbortSignal };
type Watcher = { epoch: number; userId?: string; reload: () => Promise<void> };
export const watchers = new Set<Watcher>();
export async function invalidateMemberDetails(
  epoch: number,
  userIds?: readonly string[],
) {
  if (userIds?.length === 0) return;
  const ids = userIds && new Set(userIds);
  await Promise.all(
    [...watchers]
      .filter(
        (w) => w.epoch === epoch && (!w.userId || !ids || ids.has(w.userId)),
      )
      .map((w) => w.reload()),
  );
}
