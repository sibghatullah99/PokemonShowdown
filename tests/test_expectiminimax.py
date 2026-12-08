import unittest

from showdownmind.agents.expectiminimax import ExpectiminimaxAgent
from showdownmind.core.types import Action, BattleState, Combatant


def state() -> BattleState:
    return BattleState(
        turn=1,
        active=Combatant("Us", 100, 100),
        opponent=Combatant("Them", 100, 100),
        legal_actions=(Action("weak", expected_damage=20), Action("strong", expected_damage=60)),
    )


class ExpectiminimaxTests(unittest.TestCase):
    def test_search_selects_better_damage_against_same_reply_set(self) -> None:
        agent = ExpectiminimaxAgent(max_depth=1, time_limit_ms=500)
        decision = agent.choose_action(state())
        self.assertEqual(decision.action.identifier, "strong")
        self.assertEqual(decision.metrics["depth_reached"], 1)
        self.assertGreater(decision.metrics["nodes_explored"], 0)

    def test_search_uses_supplied_opponent_actions(self) -> None:
        def dangerous_reply(_state: BattleState) -> tuple[Action, ...]:
            return (Action("counter", expected_damage=200),)

        agent = ExpectiminimaxAgent(
            max_depth=2, time_limit_ms=500, opponent_action_provider=dangerous_reply
        )
        decision = agent.choose_action(state())
        self.assertIn(decision.action, state().legal_actions)
        self.assertGreaterEqual(decision.metrics["nodes_pruned"], 0)

    def test_tiny_time_budget_returns_legal_fallback(self) -> None:
        agent = ExpectiminimaxAgent(max_depth=8, time_limit_ms=0.001)
        decision = agent.choose_action(state())
        self.assertIn(decision.action, state().legal_actions)
        self.assertEqual(decision.metrics["depth_reached"], 0)

