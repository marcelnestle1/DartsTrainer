"""Unit tests for X01 leg rules (Double-In, Double-Out, Busts)."""

from __future__ import annotations

import unittest

from darts_trainer.models import parse_individual_visit, parse_total_visit
from darts_trainer.stats import evaluate_x01_leg, evaluate_x01_session


class TestX01LegRules(unittest.TestCase):
    def test_double_in_ignores_throws_before_first_double(self) -> None:
        visits = [
            parse_individual_visit("20, t20, 1"),
            parse_individual_visit("5, d20, 20"),
        ]
        state = evaluate_x01_leg(visits, start_score=301, double_in=True, double_out=True)

        self.assertTrue(state.opened)
        self.assertEqual(state.visit_results[0].outcome, "no_in")
        self.assertEqual(state.visit_results[0].effective_score, 0)
        self.assertEqual(state.visit_results[1].outcome, "normal")
        self.assertEqual(state.visit_results[1].effective_score, 60)
        self.assertEqual(state.remaining, 241)
        self.assertEqual(state.darts_thrown, 6)
        self.assertEqual(state.scored_points, 60)

    def test_double_out_checkout_and_bust_rules(self) -> None:
        # Bust by going below 0
        visits = [
            parse_individual_visit("t20, t20, t20"),  # 180 -> 121
            parse_individual_visit("t20, t20, 20"),   # 140 -> bust
        ]
        state = evaluate_x01_leg(visits, start_score=301, double_in=False, double_out=True)
        self.assertEqual(state.remaining, 121)
        self.assertEqual(state.visit_results[1].outcome, "bust")
        self.assertEqual(state.visit_results[1].effective_score, 0)

        # Bust by leaving 1 with Double-Out
        state = evaluate_x01_leg(
            [parse_individual_visit("20, 19")],
            start_score=40,
            double_in=False,
            double_out=True,
        )
        self.assertEqual(state.remaining, 40)
        self.assertEqual(state.visit_results[0].outcome, "bust")

        # Bust by hitting 0 with a single instead of double
        state = evaluate_x01_leg(
            [parse_individual_visit("20, 20")],
            start_score=40,
            double_in=False,
            double_out=True,
        )
        self.assertEqual(state.remaining, 40)
        self.assertEqual(state.visit_results[0].outcome, "bust")
        self.assertFalse(state.checked_out)

        # Valid Double-Out checkout
        state = evaluate_x01_leg(
            [parse_individual_visit("d20")],
            start_score=40,
            double_in=False,
            double_out=True,
        )
        self.assertEqual(state.remaining, 0)
        self.assertEqual(state.visit_results[0].outcome, "checkout")
        self.assertTrue(state.checked_out)

    def test_total_visit_respects_double_out_checkout(self) -> None:
        state = evaluate_x01_leg(
            [parse_total_visit("40")],
            start_score=40,
            double_in=False,
            double_out=True,
        )
        self.assertEqual(state.visit_results[0].outcome, "bust")
        self.assertEqual(state.remaining, 40)
        self.assertFalse(state.checked_out)

        state_straight = evaluate_x01_leg(
            [parse_total_visit("40")],
            start_score=40,
            double_in=False,
            double_out=False,
        )
        self.assertEqual(state_straight.visit_results[0].outcome, "checkout")
        self.assertEqual(state_straight.remaining, 0)
        self.assertTrue(state_straight.checked_out)

    def test_session_starts_new_leg_after_checkout(self) -> None:
        visits = [
            parse_individual_visit("d20"),          # Leg 1 checkout (40 -> 0)
            parse_individual_visit("20"),           # Leg 2 starts fresh (40 -> 20)
        ]
        session = evaluate_x01_session(visits, start_score=40, double_in=False, double_out=True)

        self.assertEqual(len(session.completed_legs), 1)
        self.assertTrue(session.completed_legs[0].checked_out)
        self.assertEqual(session.current_leg_number, 2)
        self.assertEqual(session.current_leg.remaining, 20)
        self.assertEqual(session.current_leg.darts_thrown, 1)
        self.assertEqual(session.visit_results[0].outcome, "checkout")
        self.assertEqual(session.visit_results[1].outcome, "normal")
        self.assertEqual(session.total_darts_thrown, 2)
        self.assertEqual(session.total_visits, 2)
        self.assertEqual(session.highest_visit, 40)
        self.assertAlmostEqual(session.average_per_three_darts, 90.0)

        # Undo last visit leaves Leg 2 freshly started at start_score
        after_undo = evaluate_x01_session(
            visits[:1], start_score=40, double_in=False, double_out=True
        )
        self.assertEqual(after_undo.current_leg_number, 2)
        self.assertEqual(after_undo.current_leg.remaining, 40)
        self.assertEqual(after_undo.current_leg.darts_thrown, 0)


if __name__ == "__main__":
    unittest.main()
