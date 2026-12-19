import { expect, it } from "vitest";
import { personaLabel } from "../PersonaLabel";
it("同名时附固定名", () => {
  const p = { name: "质量", fixedName: "quality", disambiguate: true };
  expect(personaLabel(p)).toBe("质量（quality）");
  expect(personaLabel({ ...p, disambiguate: false })).toBe("质量");
  expect(personaLabel({ ...p, name: "quality" })).toBe("quality");
});
