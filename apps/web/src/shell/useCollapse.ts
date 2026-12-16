// 042 主栏与二级栏联动（FR-003、FR-015；data-model 3.8）：
// 上下文键 = (当前模块, 是否窄屏)，键变化时按表重新初始化；手动操作只改内存，两个面板最多一个展开。
import { useEffect, useState } from "react";

export const NARROW_MAX = 850;

export type MainState = "expanded" | "rail";
export type SubState = "expanded" | "rail" | "absent";
export interface Layout {
  main: MainState;
  sub: SubState;
}

const isNarrow = () => window.innerWidth <= NARROW_MAX;

export function useNarrow() {
  const [narrow, setNarrow] = useState(isNarrow);
  useEffect(() => {
    const update = () => setNarrow(isNarrow());
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return narrow;
}

export function initialLayout(narrow: boolean, hasSub: boolean): Layout {
  if (narrow) return { main: "rail", sub: hasSub ? "rail" : "absent" };
  return hasSub
    ? { main: "rail", sub: "expanded" }
    : { main: "expanded", sub: "absent" };
}

export function useCollapse(moduleId: string | null, hasSub: boolean) {
  const narrow = useNarrow();
  const key = `${moduleId ?? ""}|${narrow ? "narrow" : "normal"}`;
  const [state, setState] = useState(() => ({
    key,
    layout: initialLayout(narrow, hasSub),
  }));
  let layout = state.layout;
  if (state.key !== key) {
    // 模块变化（含前进后退）或跨越窄屏分界：按表重新初始化
    layout = initialLayout(narrow, hasSub);
    setState({ key, layout });
  }
  const set = (next: Layout) => setState({ key, layout: next });
  const absentOr = (s: SubState): SubState => (hasSub ? s : "absent");
  return {
    layout,
    expandMain: () => set({ main: "expanded", sub: absentOr("rail") }),
    collapseMain: () => set({ main: "rail", sub: absentOr("rail") }),
    expandSub: () => set({ main: "rail", sub: "expanded" }),
    collapseSub: () => set({ main: "rail", sub: "rail" }),
  };
}
