from collections import Counter
from unittest import TestCase

from app.services.behavior_analyzer import _confidence, _game_state_style


class FakeAggregate:
    def __init__(self):
        self.style_counts = Counter()
        self.style_game_counts = Counter()


class BehaviorConfidenceTests(TestCase):
    def test_three_opportunities_is_not_high_confidence(self):
        self.assertLess(_confidence(3, 3), 0.7)

    def test_no_opportunities_has_zero_confidence(self):
        self.assertEqual(_confidence(0, 10), 0.0)

    def test_many_opportunities_across_many_games_can_be_high_confidence(self):
        self.assertGreaterEqual(_confidence(20, 6), 0.7)

    def test_game_state_metrics_keep_metric_specific_game_counts(self):
        agg = FakeAggregate()
        agg.style_counts[("forcing", "behind", "opportunities")] = 3
        agg.style_counts[("forcing", "behind", "choices")] = 1
        agg.style_game_counts[("forcing", "behind", "opportunities")] = 1
        agg.style_counts[("risk", "behind", "opportunities")] = 22
        agg.style_counts[("risk", "behind", "choices")] = 4
        agg.style_game_counts[("risk", "behind", "opportunities")] = 7

        state = _game_state_style(agg, "behind")

        self.assertEqual(state.forcing_move_opportunities, 3)
        self.assertEqual(state.forcing_move_games_with_evidence, 1)
        self.assertEqual(state.risk_opportunities, 22)
        self.assertEqual(state.risk_games_with_evidence, 7)
