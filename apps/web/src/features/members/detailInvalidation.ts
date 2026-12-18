type Watcher = { epoch: number; userId: string; reload: () => Promise<void> };
export const watchers = new Set<Watcher>();
export async function invalidateMemberDetails(
  epoch: number,
  userIds?: readonly string[],
) {
  const ids = userIds && new Set(userIds);
  await Promise.all(
    [...watchers]
      .filter((w) => w.epoch === epoch && (!ids || ids.has(w.userId)))
      .map((w) => w.reload()),
  );
}
