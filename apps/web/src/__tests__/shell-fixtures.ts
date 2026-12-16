// 042 测试夹具：外壳会话初始化的响应（形状按契约 ShellSession；内容为测试数据，不进入生产代码）
import type { ShellSession } from "@contexture/ts-api";

export const MODULE_IDS = [
  "home",
  "explore",
  "connections",
  "govern",
  "context-center",
] as const;

export function shellSession(
  overrides: Partial<ShellSession> = {},
  name = "真实工程师",
): ShellSession {
  return {
    user: {
      tenant_id: "local",
      user_id: "subject-1",
      display_name: name,
      roles: ["ai-engineer"],
    },
    isAdmin: false,
    personas: [],
    currentPersona: { state: "none" },
    currentDomain: null,
    navigation: {
      source: "default",
      items: MODULE_IDS.map((id) => ({ type: "module" as const, id })),
    },
    permissions: {},
    ...overrides,
  };
}

export const QE = {
  id: "11111111-1111-4111-8111-111111111111",
  fqn: "QualityEngineer",
  name: "质量工程师",
};
export const SQE = {
  id: "22222222-2222-4222-8222-222222222222",
  fqn: "SupplierQualityEngineer",
  name: "供应商质量工程师",
};
export const DEFAULT_NAV = shellSession().navigation;
