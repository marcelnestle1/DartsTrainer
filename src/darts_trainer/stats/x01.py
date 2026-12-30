"""X01 leg rules engine supporting Double-In, Double-Out, and Bust detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Sequence

from darts_trainer.models import Throw, Visit

VisitOutcome = Literal["normal", "no_in", "bust", "checkout"]


def is_double_throw(throw: Throw) -> bool:
    """Return True if the throw hit a double ring or Double Bull (50)."""
    return throw.multiplier == 2


@dataclass(frozen=True)
class X01VisitResult:
    """Evaluation result for a single visit inside an X01 leg."""

    outcome: VisitOutcome
    effective_score: int
    darts_counted: int
    remaining_before: int
    remaining_after: int
    opened_after: bool


@dataclass(frozen=True)
class X01LegState:
    """Aggregated state and statistics for an X01 leg derived from its visits."""

    start_score: int
    remaining: int
    opened: bool
    checked_out: bool
    double_in: bool
    double_out: bool
    darts_thrown: int
    total_visits: int
    scored_points: int
    average_per_dart: float
    average_per_three_darts: float
    highest_visit: int
    visit_results: tuple[X01VisitResult, ...]


@dataclass(frozen=True)
class X01SessionState:
    """State of an X01 session split into completed legs and the active leg."""

    completed_legs: tuple[X01LegState, ...]
    current_leg: X01LegState
    current_leg_number: int
    visit_results: tuple[X01VisitResult, ...]
    total_darts_thrown: int = 0
    total_visits: int = 0
    total_scored_points: int = 0
    average_per_dart: float = 0.0
    average_per_three_darts: float = 0.0
    highest_visit: int = 0


def evaluate_x01_session(
    visits: Sequence[Visit],
    *,
    start_score: int,
    double_in: bool = False,
    double_out: bool = True,
) -> X01SessionState:
    """Evaluate a sequence of visits across multiple X01 legs.

    Whenever a visit finishes a leg with a valid checkout, a new leg starts
    automatically with the next visit (and immediately after the checkout so
    the UI resets to ``start_score``).
    """
    completed_legs: list[X01LegState] = []
    all_visit_results: list[X01VisitResult] = []
    current_visits: list[Visit] = []

    for visit in visits:
        current_visits.append(visit)
        leg_state = evaluate_x01_leg(
            current_visits,
            start_score=start_score,
            double_in=double_in,
            double_out=double_out,
        )
        if leg_state.checked_out:
            completed_legs.append(leg_state)
            all_visit_results.extend(leg_state.visit_results)
            current_visits = []

    current_leg = evaluate_x01_leg(
        current_visits,
        start_score=start_score,
        double_in=double_in,
        double_out=double_out,
    )
    all_visit_results.extend(current_leg.visit_results)

    all_legs = [*completed_legs, current_leg]
    total_darts = sum(leg.darts_thrown for leg in all_legs)
    total_visits = sum(leg.total_visits for leg in all_legs)
    total_scored = sum(leg.scored_points for leg in all_legs)
    avg_1 = total_scored / total_darts if total_darts else 0.0
    highest_visit = max((leg.highest_visit for leg in all_legs), default=0)

    return X01SessionState(
        completed_legs=tuple(completed_legs),
        current_leg=current_leg,
        current_leg_number=len(completed_legs) + 1,
        visit_results=tuple(all_visit_results),
        total_darts_thrown=total_darts,
        total_visits=total_visits,
        total_scored_points=total_scored,
        average_per_dart=avg_1,
        average_per_three_darts=avg_1 * 3,
        highest_visit=highest_visit,
    )


def evaluate_x01_leg(
    visits: Sequence[Visit],
    *,
    start_score: int,
    double_in: bool = False,
    double_out: bool = True,
) -> X01LegState:
    """Evaluate an X01 leg from its sequence of visits.

    Rules:
    - Double-In: points only count starting from the first double (or DB/50).
      Throws before opening count as 0 points but still count as thrown darts.
    - Double-Out: to reach 0, the finishing throw must be a double (or DB/50).
      Reaching 1 or reaching 0 without a double is a bust.
    - Bust: reaching < 0 (or 1 / non-double 0 with Double-Out) resets the
      remaining score to the value before the visit. The visit still counts
      for darts thrown with 0 effective points.
    """
    remaining = start_score
    opened = not double_in
    checked_out = False
    darts_thrown = 0
    scored_points = 0
    highest_visit = 0
    visit_results: list[X01VisitResult] = []

    for visit in visits:
        if checked_out:
            break

        remaining_before = remaining
        visit_darts = visit.darts_count

        if visit.throws:
            visit_remaining = remaining_before
            visit_opened = opened
            visit_points = 0
            outcome: VisitOutcome = "normal"

            for throw in visit.throws:
                if not visit_opened:
                    if is_double_throw(throw):
                        visit_opened = True
                    else:
                        continue

                next_remaining = visit_remaining - throw.score
                if next_remaining < 0:
                    outcome = "bust"
                    visit_points = 0
                    visit_remaining = remaining_before
                    break
                if double_out and next_remaining == 1:
                    outcome = "bust"
                    visit_points = 0
                    visit_remaining = remaining_before
                    break
                if next_remaining == 0:
                    if double_out and not is_double_throw(throw):
                        outcome = "bust"
                        visit_points = 0
                        visit_remaining = remaining_before
                        break
                    visit_points += throw.score
                    visit_remaining = 0
                    outcome = "checkout"
                    checked_out = True
                    break

                visit_points += throw.score
                visit_remaining = next_remaining

            if outcome == "normal" and not visit_opened:
                outcome = "no_in"

            remaining = visit_remaining
            opened = visit_opened
            effective_score = visit_points
        else:
            # 3-dart total visit (individual multipliers unknown)
            score = visit.score
            next_remaining = remaining_before - score
            if not opened:
                outcome = "no_in"
                effective_score = 0
            elif next_remaining < 0 or (double_out and next_remaining == 1):
                outcome = "bust"
                effective_score = 0
            elif next_remaining == 0:
                if double_out:
                    # Without individual darts we cannot confirm a double checkout
                    outcome = "bust"
                    effective_score = 0
                else:
                    outcome = "checkout"
                    effective_score = score
                    remaining = 0
                    checked_out = True
            else:
                outcome = "normal"
                effective_score = score
                remaining = next_remaining

        darts_thrown += visit_darts
        scored_points += effective_score
        if effective_score > highest_visit:
            highest_visit = effective_score

        visit_results.append(
            X01VisitResult(
                outcome=outcome,
                effective_score=effective_score,
                darts_counted=visit_darts,
                remaining_before=remaining_before,
                remaining_after=remaining,
                opened_after=opened,
            )
        )

    avg_1 = scored_points / darts_thrown if darts_thrown else 0.0
    return X01LegState(
        start_score=start_score,
        remaining=remaining,
        opened=opened,
        checked_out=checked_out,
        double_in=double_in,
        double_out=double_out,
        darts_thrown=darts_thrown,
        total_visits=len(visit_results),
        scored_points=scored_points,
        average_per_dart=avg_1,
        average_per_three_darts=avg_1 * 3,
        highest_visit=highest_visit,
        visit_results=tuple(visit_results),
    )
