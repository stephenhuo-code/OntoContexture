import { it, expect } from "vitest";
import { anyVisible, draftFrom, itemsFrom } from "../../shell/PersonaNavEditor";
import { navigationTarget } from "./navigation";

it("matches an explicit target by UUID across the complete catalog, never by name or first position", () => {
  const rows = Array.from({ length: 201 }, (_, i) => ({
    id: String(i),
    name: "重复",
  }));
  expect(navigationTarget(rows, "200", "0")).toBe("200");
  expect(navigationTarget(rows.slice(0, 200), "200", "0")).toBeUndefined();
  expect(navigationTarget(undefined, "200", "0")).toBeUndefined();
  expect(navigationTarget(rows, undefined, "100")).toBe("100");
  expect(navigationTarget(rows, undefined, "gone")).toBe("0");
  expect(navigationTarget([], undefined, "0")).toBeUndefined();
});
it("excludes hidden, empty and unknown modules, preserves order when moving to More", () => {
  const draft = draftFrom(undefined);
  const saved = itemsFrom(draft);
  const row = draft.top.shift()!;
  draft.more.push(row);
  draft.top.forEach((item) => {
    item.hidden = true;
  });
  draft.moreHidden = true;
  expect(anyVisible(draft)).toBe(false);
  draft.moreHidden = false;
  expect(anyVisible(draft)).toBe(true);
  const moved = itemsFrom(draft);
  expect(moved.find((i) => i.id === "more")?.children?.[0].id).toBe(row.id);
  expect(itemsFrom(draftFrom(undefined))).toEqual(saved);
  draft.more = [];
  expect(anyVisible(draft)).toBe(false);
  expect(
    anyVisible(
      draftFrom([
        ...itemsFrom(draft),
        { id: "foreign", title: "foreign", pageId: "foreign", isHidden: false },
        { ...saved[0], isHidden: true },
      ]),
    ),
  ).toBe(false);
});
