"""T064 只汇总本次隔离窗口的测量，不推导生产配置。"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    elapsed: float
    source: str
    budget: float
    duration: float
    calls: int
    peak_bytes: int

    def __post_init__(self) -> None:
        if (
            self.source not in {"runtime", "ingress"}
            or self.calls <= 0
            or self.peak_bytes <= 0
            or not all(
                math.isfinite(v) and v > 0 for v in (self.budget, self.duration, self.elapsed)
            )
            or self.duration >= self.budget
        ):
            raise ValueError("缺少可核实的读取窗口或已超时")


def report(samples: list[Sample]) -> dict[str, float]:
    times = sorted(s.elapsed for s in samples)
    if not times:
        raise ValueError("没有实测样本")
    return {
        "n": len(times),
        "p50_s": times[math.ceil(len(times) * 0.5) - 1],
        "p95_s": times[math.ceil(len(times) * 0.95) - 1],
        "max_calls": max(s.calls for s in samples),
        "peak_bytes": max(s.peak_bytes for s in samples),
        "min_margin_s": min(s.budget - s.duration for s in samples),
    }
