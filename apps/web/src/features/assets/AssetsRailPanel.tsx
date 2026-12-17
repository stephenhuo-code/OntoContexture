import { useState, type PointerEvent } from "react";
import { AssetsRail } from "./AssetsRail";

// 探索页左侧栏（042 FR-004：原 006 二级栏内容移为探索页自身左侧栏）：
// 可拖动或用方向键调整宽度，宽度只保存在本人浏览器（沿用 006 的键与上下限）
const WIDTH_KEY = "ctx.secondaryWidth";
const MIN_WIDTH = 200;
const MAX_WIDTH = 480;
const DEFAULT_WIDTH = 236;
const clamp = (w: number) =>
  Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, Math.round(w)));

function storedWidth(): number {
  try {
    const v = Number(localStorage.getItem(WIDTH_KEY));
    return v ? clamp(v) : DEFAULT_WIDTH;
  } catch {
    return DEFAULT_WIDTH;
  }
}

function useRailWidth() {
  const [width, setWidth] = useState(storedWidth);
  const set = (w: number) => {
    const next = clamp(w);
    setWidth(next);
    try {
      localStorage.setItem(WIDTH_KEY, String(next));
    } catch {
      /* 浏览器禁用存储时只在本次页面内生效 */
    }
  };
  return [width, set] as const;
}

export function AssetsRailPanel() {
  const [width, setWidth] = useRailWidth();
  const drag = (e: PointerEvent<HTMLDivElement>) => {
    e.preventDefault(); // 拖动时不选中页面文字
    const startX = e.clientX;
    const startW = width;
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    const move = (ev: globalThis.PointerEvent) =>
      setWidth(startW + ev.clientX - startX);
    const up = () => {
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerup", up);
      document.body.classList.remove("resizing");
    };
    document.body.classList.add("resizing");
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", up);
  };
  return (
    <aside
      className="assets-rail"
      id="assets-rail"
      style={{ width, flexBasis: width }}
    >
      <AssetsRail />
      <div
        role="separator"
        aria-label="调整浏览栏宽度"
        aria-orientation="vertical"
        aria-valuemin={MIN_WIDTH}
        aria-valuemax={MAX_WIDTH}
        aria-valuenow={width}
        tabIndex={0}
        className="rail-resizer"
        onPointerDown={drag}
        onDoubleClick={() => setWidth(DEFAULT_WIDTH)}
        onKeyDown={(e) => {
          const step = { ArrowLeft: -16, ArrowRight: 16 }[e.key];
          if (step) setWidth(width + step);
          else if (e.key === "Home") setWidth(MIN_WIDTH);
          else if (e.key === "End") setWidth(MAX_WIDTH);
          else return;
          e.preventDefault();
        }}
      />
    </aside>
  );
}
