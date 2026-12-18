import { createContext } from "react";
import type { ApiError } from "@contexture/ts-api";
export const MemberAccessLoss = createContext<
  ((error: ApiError) => void) | undefined
>(undefined);
