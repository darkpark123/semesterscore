"""Shared scoring pieces: the Factor record and small math helpers."""
from dataclasses import dataclass
from typing import Any


@dataclass
class Factor:
    """One explainable score. score=None means 'no data' (the factor is skipped and the rest reweighted)."""
    key: str
    label: str
    score: float | None
    reason: str
    source: str
    raw: Any = None


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def combine(factors: list[Factor], weights: dict[str, float] | None = None) -> float | None:
    """Weighted mean over factors that have data; None if none do. Missing ones are reweighted away."""
    pairs = [(f.score, (weights or {}).get(f.key, 1.0)) for f in factors if f.score is not None]
    total = sum(w for _, w in pairs)
    return round(sum(s * w for s, w in pairs) / total, 1) if total else None


def percentiles(values: dict[str, float]) -> dict[str, float]:
    """Percentile rank 0-100 within the set (ties share the mid-rank). One value alone -> 50."""
    vals = list(values.values())
    n = len(vals)
    if n <= 1:
        return {k: 50.0 for k in values}
    return {k: round(100 * (sum(x < v for x in vals) + 0.5 * (sum(x == v for x in vals) - 1)) / (n - 1), 1)
            for k, v in values.items()}
