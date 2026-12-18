// Only an independent visit may fall back to the current or first visible entry.
export function navigationTarget(
  rows: readonly { id: string }[] | undefined,
  requested?: string,
  current?: string,
): string | undefined {
  if (!rows) return undefined;
  if (requested !== undefined)
    return rows.find((row) => row.id === requested)?.id;
  return rows.find((row) => row.id === current)?.id ?? rows[0]?.id;
}
