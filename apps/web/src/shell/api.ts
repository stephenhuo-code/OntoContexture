// 042 外壳接口客户端（/bff/v1/shell/*）：同源、只带会话 Cookie；错误保留状态、错误码与 trace_id
import type {
  DomainNode,
  DomainRef,
  NavigationItem,
  PersonaChoice,
  PersonaChoiceResult,
  PersonaRef,
  ShellNavigation,
  ShellSession,
  WriteOutcome,
} from "@contexture/ts-api";
import { ApiFailure, toApiError } from "../api";

async function call<T>(
  method: "GET" | "PUT",
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(
      new Request(new URL(path, window.location.origin), {
        method,
        signal,
        cache: "no-store",
        credentials: "same-origin",
        headers:
          body === undefined
            ? undefined
            : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      }),
    );
  } catch {
    throw new ApiFailure(0);
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(await response.text());
  } catch {
    parsed = undefined;
  }
  if (!response.ok)
    throw new ApiFailure(response.status, toApiError(parsed, response.status));
  if (parsed === undefined) throw new ApiFailure(500);
  return parsed as T;
}

export const loadShellSession = (signal?: AbortSignal) =>
  call<ShellSession>("GET", "/bff/v1/shell/session", undefined, signal);

export const choosePersona = (choice: PersonaChoice, signal?: AbortSignal) =>
  call<PersonaChoiceResult>("PUT", "/bff/v1/shell/persona", choice, signal);

export const loadDomains = async (signal?: AbortSignal) =>
  (
    await call<{ domains: DomainNode[] }>(
      "GET",
      "/bff/v1/shell/domains",
      undefined,
      signal,
    )
  ).domains;

export const applyDomain = async (
  domainFqn: string | null,
  expectedLoginInstance?: string,
) =>
  (
    await call<{ currentDomain: DomainRef | null }>(
      "PUT",
      "/bff/v1/shell/domain",
      {
        domainFqn,
        expectedLoginInstance,
      },
    )
  ).currentDomain;

export const loadAllPersonas = async (signal?: AbortSignal) =>
  (
    await call<{ personas: PersonaRef[] }>(
      "GET",
      "/bff/v1/shell/personas",
      undefined,
      signal,
    )
  ).personas;

export const loadNavigation = (personaId: string, signal?: AbortSignal) =>
  call<ShellNavigation>(
    "GET",
    `/bff/v1/shell/navigation/${encodeURIComponent(personaId)}`,
    undefined,
    signal,
  );

export const saveNavigation = (personaId: string, items: NavigationItem[]) =>
  call<{ outcome: WriteOutcome; navigation: ShellNavigation }>(
    "PUT",
    `/bff/v1/shell/navigation/${encodeURIComponent(personaId)}`,
    { items },
  );

export const loadTaskCount = async (signal?: AbortSignal) =>
  (
    await call<{ open: number }>(
      "GET",
      "/bff/v1/shell/task-count",
      undefined,
      signal,
    )
  ).open;
