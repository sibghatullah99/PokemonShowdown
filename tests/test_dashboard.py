import unittest

from showdownmind.agents.nash_player import NashAgent
from showdownmind.core.types import Action, BattleState, Combatant
from showdownmind.dashboard.commentator import DecisionCommentator
from showdownmind.dashboard.sample_data import demo_snapshot
from showdownmind.dashboard.state import DashboardSnapshot, TelemetryStore


class DashboardTests(unittest.TestCase):
    def test_snapshot_round_trip_preserves_dashboard_data(self) -> None:
        snapshot = demo_snapshot()
        restored = DashboardSnapshot.from_dict(snapshot.to_dict())
        self.assertEqual(restored.turn, snapshot.turn)
        self.assertEqual(restored.payoff_values, snapshot.payoff_values)

    def test_store_returns_last_published_snapshot(self) -> None:
        snapshot = demo_snapshot()
        store = TelemetryStore(snapshot)
        updated = DashboardSnapshot.from_dict({**snapshot.to_dict(), "turn": 7})
        store.publish(updated)
        self.assertEqual(store.read().turn, 7)

    def test_commentator_mentions_mixed_strategy(self) -> None:
        state = BattleState(1, Combatant("A", 100, 100), Combatant("B", 100, 100), (Action("a", expected_damage=10), Action("b", expected_damage=5)))
        explanation = DecisionCommentator().explain(NashAgent(seed=1).choose_action(state))
        self.assertIn("action mix", explanation)
