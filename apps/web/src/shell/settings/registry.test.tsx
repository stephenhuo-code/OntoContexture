import { expect, it, vi } from "vitest";
import {
  registerSettingsSection,
  registerProfileExtension,
  settingsRegistry,
} from "./index";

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
