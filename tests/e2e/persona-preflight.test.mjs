import test from "node:test";
import assert from "node:assert/strict";
import { verifyPage, verifyState } from "./helpers/persona-preflight.ts";
const a = "00000000-0000-4000-8000-000000000046";
const b = "00000000-0000-4000-8000-000000000047";
const row = { id: a, type: "persona", systemDefault: true };
const page = { items: [row], canCreate: false, canCreateWithMembers: false };
test("refuses incomplete pages and enabled or unknown write guards", () => {
  for (const patch of [
    { canCreate: true },
    { canCreateWithMembers: null },
    { items: null },
    { items: [{ ...row, type: "user" }] },
    { items: [{ ...row, id: ".." }] },
    { next: "" },
    { items: [], next: "c" },
  ]) {
    assert.throws(() =>
      verifyPage({ ...page, ...patch }, new Map(), new Set()),
    );
  }
});
test("terminates on duplicates and cursor cycles", () => {
  const rows = new Map(),
    seen = new Set();
  assert.equal(verifyPage({ ...page, next: "c" }, rows, seen), "c");
  assert.throws(() => verifyPage(page, rows, seen));
  assert.throws(() =>
    verifyPage({ ...page, items: [{ ...row, id: b }], next: "c" }, rows, seen),
  );
});
test("compares both traversals, explicit default and verified guard without logging data", () => {
  const rows = new Map([
    [a, true],
    [b, false],
  ]);
  const state = { current: row, canChange: false };
  verifyState(
    rows,
    new Map([
      [b, false],
      [a, true],
    ]),
    state,
  );
  verifyState(new Map(), new Map(), { current: null, canChange: false });
  for (const other of [
    new Map([[a, true]]),
    new Map([
      [b, true],
      [a, false],
    ]),
  ])
    assert.throws(() => verifyState(rows, other, state));
  for (const patch of [
    { current: null },
    { current: undefined },
    { current: { ...row, id: b } },
    { current: { ...row, type: "user" } },
    { canChange: true },
  ])
    assert.throws(() => verifyState(rows, rows, { ...state, ...patch }));
  const multiple = new Map([
    [a, true],
    [b, true],
  ]);
  assert.throws(() => verifyState(multiple, multiple, state));
});
