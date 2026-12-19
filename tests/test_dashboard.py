import unittest

from showdownmind.agents.nash_player import NashAgent
from showdownmind.core.types import Action, BattleState, Combatant
from showdownmind.dashboard.arena import MAX_HP, TURN_LIMIT, Arena, Matchup
from showdownmind.dashboard.commentator import DecisionCommentator
from showdownmind.dashboard.sample_data import demo_snapshot
from showdownmind.dashboard.state import DashboardSnapshot, TelemetryStore


class DashboardTests(unittest.TestCase):
    def test_arena_records_both_decisions_and_simultaneous_damage(self) -> None:
        arena = Arena(Matchup(engines=("Opponent-Adaptive", "Max-Damage")))
        arena.advance()
        first = arena.turns[0]
        self.assertEqual(first.number, 1)
        self.assertEqual(first.hp, (MAX_HP - first.damage[1], MAX_HP - first.damage[0]))
        self.assertTrue(all(d.rationale for d in first.decisions))
        self.assertEqual(first.decisions[0].metrics["observed_opponent_moves"], 0)
        arena.advance()
        self.assertEqual(arena.turns[1].decisions[0].metrics["observed_opponent_moves"], 1)

    def test_finishing_and_stepping_replay_the_same_seed(self) -> None:
        matchup = Matchup(species=("Gengar", "Gengar"), engines=("Random", "Max-Damage"))
        stepped, automatic = Arena(matchup), Arena(matchup)
        for _ in range(TURN_LIMIT):
            if stepped.ended:
                break
            stepped.advance()
        self.assertTrue(stepped.ended)
        automatic.finish()
        automatic.advance()
        self.assertEqual(automatic.turns, stepped.turns)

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
