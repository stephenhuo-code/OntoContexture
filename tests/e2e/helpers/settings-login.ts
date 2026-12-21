import type { Page } from "@playwright/test";
import { login as shellLogin } from "./login";
import { windowAccount } from "./settings-window";
export { logout } from "./login";

export async function login(
  page: Page,
  role: string,
  target = "/home",
  options: { persona?: "later" | "keep" } = {},
) {
  const { username, password } = windowAccount(role, process.env);
  try {
    return await shellLogin(page, username, target, { ...options, password });
  } catch {
    // Playwright 的填表异常可能包含输入值。
    throw Error("045 登录或外壳初始化失败 " + role);
  }
}
