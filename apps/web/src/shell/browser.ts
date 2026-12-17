// 整页跳转的唯一出口（测试中可替换）
export const browser = {
  replace(url: string) {
    window.location.replace(url);
  },
};

/**
 * 应用领域后重新加载时从地址中去掉的分页参数（FR-038）。
 * 截至 042，织境地址中没有分页参数（005/006 只用 tab、task；资产搜索条件不写入地址），
 * 后续特性在地址中引入分页参数时登记于此。
 */
export const PAGING_PARAMS: readonly string[] = [];

/** 以当前路由地址整页重新加载（由路由提供 pathname 与 search，与浏览器地址一致） */
export function reloadWithoutPaging(location: {
  pathname: string;
  search: string;
}) {
  const params = new URLSearchParams(location.search);
  for (const key of PAGING_PARAMS) params.delete(key);
  const query = params.toString();
  browser.replace(`${location.pathname}${query ? `?${query}` : ""}`);
}
