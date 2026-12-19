import type { Target, ProfileExtensionProps } from "../registry";
import { expectTypeOf } from "vitest";
import { expect, it, vi } from "vitest";
import {
  registerSettingsSection,
  registerProfileExtension,
  settingsRegistry,
} from "../index";

it("keeps registrations isolated and removes only their owner", () => {
  const Section = vi.fn(() => null);
  const remove = registerSettingsSection("assets", Section);
  expect(settingsRegistry.section("assets")).toBe(Section);
  expect(() => registerSettingsSection("assets", Section)).toThrow();
  expect(Section).not.toHaveBeenCalled();
  remove();
  const newer = registerSettingsSection("assets", Section);
  remove();
  expect(settingsRegistry.section("assets")).toBe(Section);
  newer();
  expect(settingsRegistry.section("assets")).toBeUndefined();
  const dispose = registerProfileExtension(Section);
  expect(settingsRegistry.extension()).toBe(Section);
  dispose();
  expect(settingsRegistry.extension()).toBeUndefined();
});

it("目标互斥，八个分区不预取，本人插槽不接受主体参数", () => {
  const targets: Target[] = [
    { section: "profile" },
    { section: "permissions" },
    { section: "preferences" },
    { section: "personas" },
    { section: "navigation" },
    { section: "members", userId: "b14c2095-2747-47ba-b707-22874600e6d3" },
    { section: "properties" },
    { section: "assets" },
  ];
  expectTypeOf<{
    section: "members";
    userId: string;
    initialTeamId: string;
  }>().not.toExtend<Target>();
  expectTypeOf<"userId">().not.toExtend<keyof ProfileExtensionProps>();
  const render = vi.fn(() => null);
  for (const { section } of targets) {
    const release = registerSettingsSection(section, render);
    expect(settingsRegistry.section(section)).toBe(render);
    release();
    expect(settingsRegistry.section(section)).toBeUndefined();
  }
  expect(render).not.toHaveBeenCalled();
});

it("跨区参数只接受合法 OM UUID，拒绝混合类型与登录标识，不向分区透传额外键", async () => {
  const { checkedTarget } = await import("../registry");
  const id = "b14c2095-2747-47ba-b707-22874600e6d3";
  expect(checkedTarget({ section: "members", userId: id })).toEqual({
    section: "members",
    userId: id,
  });
  expect(checkedTarget({ section: "members", initialTeamId: id })).toEqual({
    section: "members",
    initialTeamId: id,
  });
  expect(checkedTarget({ section: "navigation", personaId: id })).toEqual({
    section: "navigation",
    personaId: id,
  });
  for (const bad of [
    null,
    { section: "members", userId: "user1" },
    { section: "members", userId: id, initialTeamId: id },
    { section: "profile", userId: id },
    { section: "navigation", personaId: "abc" },
    { section: "assets", tab: "unknown" },
    { section: "permissions", next: "/other" },
    { section: "members", initialTeamId: "" },
  ]) {
    expect(checkedTarget(bad)).toBeUndefined();
  }
});
