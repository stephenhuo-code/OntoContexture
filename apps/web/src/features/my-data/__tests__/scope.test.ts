import { expect, it } from "vitest";
import { scopeKey, requestSlot } from "../scope";
it("isolates scope changes and drops superseded responses", () => {
  const fields = [
    "session",
    "tenant",
    "user",
    "persona",
    "domain",
    "membership",
    "authorization",
  ] as const;
  const ctx = {
    session: "a",
    tenant: "b",
    user: "c",
    persona: "d",
    domain: "e",
    membership: "f",
    authorization: "g",
    epoch: 1,
  };
  for (const field of [...fields, "epoch"])
    expect(scopeKey({ ...ctx, [field]: "changed" })).not.toBe(scopeKey(ctx));
  const host = new AbortController();
  const slot = requestSlot(host.signal);
  const first = slot.next(),
    last = slot.next();
  expect(first.aborted).toBe(true);
  expect(last.aborted).toBe(false);
  host.abort();
  expect(last.aborted).toBe(true);
  expect(slot.next().aborted).toBe(true);
});
