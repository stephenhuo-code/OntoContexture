type Rows = Map<string, boolean>;
function requireState(condition: unknown): asserts condition {
  if (!condition) throw Error("目录、默认或关闭门禁不一致");
}
function reference(value: unknown): string {
  requireState(
    value &&
      typeof value === "object" &&
      "type" in value &&
      value.type === "persona" &&
      "id" in value &&
      typeof value.id === "string" &&
      /^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(value.id),
  );
  return value.id;
}
export function verifyPage(
  page: Record<string, unknown>,
  rows: Rows,
  seen: Set<string>,
) {
  requireState(
    page.canCreate === false &&
      page.canCreateWithMembers === false &&
      Array.isArray(page.items),
  );
  for (const row of page.items) {
    const key = reference(row);
    requireState(!rows.has(key) && typeof row.systemDefault === "boolean");
    rows.set(key, row.systemDefault);
  }
  if (page.next === undefined) return;
  requireState(
    typeof page.next === "string" &&
      page.next.trim() &&
      page.items.length &&
      !seen.has(page.next),
  );
  seen.add(page.next);
  return page.next;
}
export function verifyState(
  first: Rows,
  second: Rows,
  state: Record<string, unknown>,
) {
  requireState(first.size === second.size && state.canChange === false);
  let current: string | null = null;
  for (const [key, marked] of first) {
    requireState(second.get(key) === marked);
    if (marked) {
      requireState(current === null);
      current = key;
    }
  }
  requireState(
    current === (state.current === null ? null : reference(state.current)),
  );
}
