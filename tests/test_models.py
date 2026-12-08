import unittest

from showdownmind.core.types import Combatant
from showdownmind.models.damage_calc import DamageCalculator
from showdownmind.models.evaluation import PositionEvaluator


class ModelTests(unittest.TestCase):
    def test_damage_estimate_rewards_stab_and_effectiveness(self) -> None:
        calculator = DamageCalculator()
        neutral = calculator.estimate(level=50, power=90, attack=120, defense=100)
        boosted = calculator.estimate(
            level=50, power=90, attack=120, defense=100, stab=True, type_effectiveness=2
        )
        self.assertGreater(boosted.expected, neutral.expected)
        self.assertLess(boosted.minimum, boosted.maximum)

    def test_damage_estimate_accounts_for_accuracy(self) -> None:
        estimate = DamageCalculator().estimate(
            level=50, power=100, attack=100, defense=100, accuracy=0.5
        )
        self.assertAlmostEqual(estimate.expected_on_turn, estimate.expected / 2)

    def test_evaluation_prefers_our_hp_advantage_and_opponent_status(self) -> None:
        evaluator = PositionEvaluator()
        winning = evaluator.evaluate(Combatant("A", 90, 100), Combatant("B", 20, 100, "brn"))
        losing = evaluator.evaluate(Combatant("A", 20, 100, "brn"), Combatant("B", 90, 100))
        self.assertGreater(winning, 0)
        self.assertLess(losing, 0)

    def test_evaluation_scores_knockout_as_terminal(self) -> None:
        value = PositionEvaluator().evaluate(Combatant("A", 1, 100), Combatant("B", 0, 100))
        self.assertEqual(value, 1000)

