import { bff, ApiFailure, toApiError } from "../../api";
import type { WriteOutcome } from "@contexture/ts-api";

async function read<T>(
  signal: AbortSignal,
  send: () => Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  signal.throwIfAborted();
  try {
    const { data, error, response } = await send();
    signal.throwIfAborted();
    if (!response.ok)
      throw new ApiFailure(response.status, toApiError(error, response.status));
    if (!data) throw new ApiFailure(502);
    return data;
  } catch (e) {
    signal.throwIfAborted();
    if (e instanceof ApiFailure) throw e;
    throw new ApiFailure(0);
  }
}

export async function loadPage(
  q: string,
  after: string | undefined,
  signal: AbortSignal,
) {
  const page = await read(signal, () =>
    bff.GET("/bff/v1/personas", {
      signal,
      cache: "no-store",
      params: { query: { q, after } },
    }),
  );
  if (
    !Array.isArray(page.items) ||
    page.items.some((row) => !row?.id || !row.name) ||
    new Set(page.items.map((row) => row.id)).size !== page.items.length ||
    (page.next !== undefined &&
      (typeof page.next !== "string" || !page.next || page.next === after))
  )
    throw new ApiFailure(502);
  const canCreate = page.canCreate === true;
  return {
    ...page,
    canCreate,
    canCreateWithMembers: canCreate && page.canCreateWithMembers === true,
  };
}
export async function loadPersona(personaId: string, signal: AbortSignal) {
  const detail = await read(signal, () =>
    bff.GET("/bff/v1/personas/{personaId}", {
      signal,
      cache: "no-store",
      params: { path: { personaId } },
    }),
  );
  if (detail.id !== personaId || !detail.name) throw new ApiFailure(502);
  const baseline =
    typeof detail.baseline === "string" && !!detail.baseline.trim();
  const canEdit = baseline && detail.canEdit === true;
  const rows = detail.directMembers;
  const unknown = {
    ...detail,
    canEdit,
    directCount: null,
    directMembers: null,
    canManageMembers: false,
  };
  if (!Array.isArray(rows) || rows.length !== detail.directCount)
    return unknown;
  const users = new Map<string, (typeof rows)[number]>();
  for (const row of rows) {
    if (
      row?.type !== "user" ||
      !row.id ||
      !row.name ||
      (users.has(row.id) && users.get(row.id)?.name !== row.name)
    )
      return unknown;
    users.set(row.id, row);
  }
  if (users.size !== rows.length)
    return { ...unknown, directMembers: [...users.values()] };
  return {
    ...detail,
    canEdit,
    canManageMembers: baseline && detail.canManageMembers === true,
  };
}
export function isPending(status: WriteOutcome["status"]) {
  return status === "pending_approval" || status === "in_progress";
}

export function verificationMessage(
  status: WriteOutcome["status"],
  verification: "verified" | "unverified" | "deferred",
) {
  if (status === "pending_approval") return "待审批";
  if (status === "in_progress") return "处理中";
  return status === "completed" && verification === "verified"
    ? "已生效"
    : "结果未核实，请重新查看";
}

export function loadSystemDefault(signal: AbortSignal) {
  return read(signal, () =>
    bff.GET("/bff/v1/personas/system-default", { signal, cache: "no-store" }),
  );
}
