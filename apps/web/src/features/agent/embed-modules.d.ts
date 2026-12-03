declare module "@omnigent/embed" {
  import type { ComponentType } from "react";
  export const OmnigentApp: ComponentType<Record<string, unknown>>;
  export function setOmnigentHostConfig(config: unknown): void;
  export const EMBED_MISSING: boolean | undefined;
}

declare module "@omnigent/embed/style";
