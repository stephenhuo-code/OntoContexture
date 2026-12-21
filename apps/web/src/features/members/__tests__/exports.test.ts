import { expect, it } from "vitest";

it("exposes the public member integration boundary without registering a host", async () => {
  const entry = import.meta.glob("../index.ts");
  const load = entry["../index.ts"];
  expect(load, "047 public exports").toBeTypeOf("function");
  expect(await load()).toMatchObject({
    MemberCandidateList: expect.any(Function),
    MemberDetailDialog: expect.any(Function),
    invalidateMemberDetails: expect.any(Function),
  });
});
