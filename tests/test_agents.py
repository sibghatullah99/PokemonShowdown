import unittest

from showdownmind.agents import MaxDamageAgent, RandomAgent
from showdownmind.core.types import Action, BattleState, Combatant


def state() -> BattleState:
    return BattleState(
        turn=1,
        active=Combatant("A", 100, 100),
        opponent=Combatant("B", 100, 100),
        legal_actions=(
            Action("safe", expected_damage=50, accuracy=1.0),
            Action("risky", expected_damage=100, accuracy=0.4),
            Action("tied", expected_damage=50, accuracy=1.0),
        ),
    )


class AgentTests(unittest.TestCase):
    def test_random_agent_is_seed_reproducible_and_legal(self) -> None:
        first = RandomAgent(seed=7).choose_action(state())
        second = RandomAgent(seed=7).choose_action(state())
        self.assertEqual(first.action, second.action)
        self.assertIn(first.action, state().legal_actions)
        self.assertAlmostEqual(sum(first.probabilities.values()), 1.0)

    def test_max_damage_uses_accuracy_adjusted_damage(self) -> None:
        decision = MaxDamageAgent().choose_action(state())
        self.assertEqual(decision.action.identifier, "safe")
        self.assertEqual(decision.metrics["expected_damage"], 50)

    def test_max_damage_breaks_ties_by_legal_action_order(self) -> None:
        decision = MaxDamageAgent().choose_action(state())
        self.assertEqual(decision.action.identifier, "safe")

