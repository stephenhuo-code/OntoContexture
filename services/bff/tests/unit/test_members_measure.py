import pytest
from members_measure import Sample, report


def test_window_summary_uses_observed_rank_and_margin() -> None:
    rows = [Sample(i, "runtime", 25, i, i, 100 * i) for i in range(20, 0, -1)]
    assert report(rows) == {
        "n": 20,
        "p50_s": 10,
        "p95_s": 19,
        "max_calls": 20,
        "peak_bytes": 2000,
        "min_margin_s": 5,
    }
    with pytest.raises(ValueError):
        report([])


@pytest.mark.parametrize(
    "source,seconds,peak",
    [
        ("header", 1, 2),
        ("runtime", float("nan"), 2),
        ("runtime", float("inf"), 2),
        ("ingress", 2, 0),
        ("runtime", 5, 2),
    ],
)
def test_unverified_samples_do_not_pass(source: str, seconds: float, peak: int) -> None:
    with pytest.raises(ValueError):
        Sample(1, source, 5, seconds, 1, peak)
