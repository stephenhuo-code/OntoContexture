/** 徽标数字：超过 99 显示“99+”（FR-050） */
export const badgeText = (n: number) => (n > 99 ? "99+" : String(n));
