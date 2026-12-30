"""Base statistics calculator for darts throws and visits."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from darts_trainer.models import Throw, Visit


@dataclass(frozen=True)
class StatsSummary:
    """Aggregated basic statistics for a sequence of throws or visits."""

    total_throws: int = 0
    total_visits: int = 0
    total_score: int = 0
    average_per_dart: float = 0.0
    average_per_three_darts: float = 0.0
    highest_throw: int = 0
    highest_visit: int = 0


class StatsCalculator:
    """Computes statistics from recorded throws and 3-dart visits."""

    def summarize(self, throws: Sequence[Throw]) -> StatsSummary:
        """Return a basic summary for a sequence of individual throws."""
        if not throws:
            return StatsSummary()

        scores = [throw.score for throw in throws]
        total_throws = len(scores)
        total_score = sum(scores)
        avg_1 = total_score / total_throws
        highest = max(scores)
        return StatsSummary(
            total_throws=total_throws,
            total_visits=total_throws,
            total_score=total_score,
            average_per_dart=avg_1,
            average_per_three_darts=avg_1 * 3,
            highest_throw=highest,
            highest_visit=highest,
        )

    def summarize_visits(self, visits: Sequence[Visit]) -> StatsSummary:
        """Return a summary across mixed individual-dart and total-score visits."""
        if not visits:
            return StatsSummary()

        total_visits = len(visits)
        total_throws = sum(visit.darts_count for visit in visits)
        total_score = sum(visit.score for visit in visits)
        avg_1 = total_score / total_throws if total_throws else 0.0
        highest_visit = max(visit.score for visit in visits)
        highest_throw = max(
            (throw.score for visit in visits for throw in visit.throws),
            default=0,
        )
        return StatsSummary(
            total_throws=total_throws,
            total_visits=total_visits,
            total_score=total_score,
            average_per_dart=avg_1,
            average_per_three_darts=avg_1 * 3,
            highest_throw=highest_throw,
            highest_visit=highest_visit,
        )
