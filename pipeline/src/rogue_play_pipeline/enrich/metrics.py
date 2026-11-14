"""Pass-rate metrics for §10.2 and §10.3 filter dashboards.

Counts are supplied by crawl/enrich jobs; this module only computes rates and
whether an alarm threshold fired. Thresholds load from ``artist_block.yaml``
(§10.3 file also hosts the shared alarm defaults).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PassRateThresholds:
    age_sfw_alarm: float
    style_keep_alarm: float


@dataclass(frozen=True)
class PassRateReport:
    """One filter's pass rate on a labelled sample."""

    filter_id: str
    passed: int
    total: int
    rate: float | None
    alarm_threshold: float
    alarm: bool

    @staticmethod
    def compute(filter_id: str, passed: int, total: int, alarm_threshold: float) -> PassRateReport:
        if total <= 0:
            return PassRateReport(filter_id, passed, total, None, alarm_threshold, False)
        rate = passed / total
        return PassRateReport(filter_id, passed, total, rate, alarm_threshold,
                              rate < alarm_threshold)


def thresholds_from_mapping(doc: object, where: str = "pass_rate") -> PassRateThresholds:
    if not isinstance(doc, dict):
        raise TypeError(f"{where}: must be a mapping")
    age = float(doc.get("age_sfw_alarm_threshold", 0.9))
    style = float(doc.get("style_keep_alarm_threshold", 0.9))
    for name, value in (("age_sfw_alarm_threshold", age), ("style_keep_alarm_threshold", style)):
        if not 0.0 < value <= 1.0:
            raise ValueError(f"{where}.{name}: must be in (0, 1]")
    return PassRateThresholds(age, style)