import unittest

from showdownmind.agents.nash_player import NashAgent
from showdownmind.core.types import Action, BattleState, Combatant


class NashAgentTests(unittest.TestCase):
    def test_nash_agent_exposes_strategy_and_heatmap_data(self) -> None:
        state = BattleState(
            turn=1,
            active=Combatant("Us", 100, 100),
            opponent=Combatant("Them", 100, 100),
            legal_actions=(Action("safe", expected_damage=80), Action("weak", expected_damage=20)),
        )
        decision = NashAgent(seed=1).choose_action(state)
        self.assertEqual(decision.action.identifier, "safe")
        self.assertAlmostEqual(sum(decision.probabilities.values()), 1.0)
        self.assertEqual(decision.context["payoff_rows"], ("safe", "weak"))
        self.assertEqual(len(decision.context["payoff_values"]), 2)

    def test_nash_agent_accepts_custom_simultaneous_payoff(self) -> None:
        state = BattleState(
            turn=1,
            active=Combatant("Us", 100, 100),
            opponent=Combatant("Them", 100, 100),
            legal_actions=(Action("attack"), Action("defend")),
        )
        payoffs = {("attack", "attack"): 0, ("attack", "defend"): -2, ("defend", "attack"): 2, ("defend", "defend"): 1}
        agent = NashAgent(
            payoff_function=lambda _state, ours, theirs: payoffs[(ours.identifier, theirs.identifier)],
            seed=3,
        )
        decision = agent.choose_action(state)
        self.assertIn(decision.action, state.legal_actions)
        self.assertAlmostEqual(sum(decision.probabilities.values()), 1.0)
