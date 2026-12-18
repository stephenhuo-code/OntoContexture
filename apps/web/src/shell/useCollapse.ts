// 042 主栏与二级栏联动（FR-003、FR-015；data-model 3.8）：
// 上下文键 = (当前模块, 是否窄屏)，键变化时按表重新初始化；手动操作只改内存，两个面板最多一个展开。
// 2026-12-17 修订：图标条没有展开按钮，点击一级模块时按 activatedLayout 展开（跨模块时在进入新模块后生效）。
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

/** 点击一级模块后的布局：有二级导航时展开二级栏、主栏不展开；没有时普通宽度展开主栏，窄屏保持图标条 */
export function activatedLayout(narrow: boolean, hasSub: boolean): Layout {
  if (hasSub) return { main: "rail", sub: "expanded" };
  return { main: narrow ? "rail" : "expanded", sub: "absent" };
}

interface State {
  key: string;
  layout: Layout;
  /** 点击其他模块后、进入该模块前暂存的布局，进入后取代初始化结果 */
  pending?: { key: string; layout: Layout };
}

export function useCollapse(
  moduleId: string | null,
  hasSub: boolean,
  compact = false,
) {
  const narrow = useNarrow();
  const keyOf = (id: string | null) =>
    `${id ?? ""}|${compact}|${narrow ? "narrow" : "normal"}`;
  const key = keyOf(moduleId);
  const [state, setState] = useState<State>(() => ({
    key,
    layout: initialLayout(narrow || (compact && !hasSub), hasSub),
  }));
  let layout = state.layout;
  if (state.key !== key) {
    // 模块变化（含前进后退）或跨越窄屏分界：按表重新初始化；由点击一级模块进入时按点击规则
    layout =
      state.pending?.key === key
        ? state.pending.layout
        : initialLayout(narrow || (compact && !hasSub), hasSub);
    setState({ key, layout });
  }
  const set = (next: Layout) => setState({ key, layout: next });
  return {
    layout,
    activate: (target: { id: string; subItems?: readonly unknown[] }) => {
      const next = activatedLayout(narrow, !!target.subItems?.length);
      if (target.id === moduleId) set(next);
      else
        setState({
          key,
          layout,
          pending: { key: keyOf(target.id), layout: next },
        });
    },
    collapseMain: () => set({ main: "rail", sub: hasSub ? "rail" : "absent" }),
    collapseSub: () => set({ main: "rail", sub: "rail" }),
    expandSub: () => set({ main: "rail", sub: "expanded" }),
  };
}
