import unittest
from pathlib import Path

from showdownmind.models.bayes_opponent import UsagePriorStore
from showdownmind.models.hmm_strategy import BattleObservation
from showdownmind.models.opponent_tracker import OpponentTracker


class OpponentTrackerTests(unittest.TestCase):
    def test_tracker_combines_revealed_move_and_strategy_event(self) -> None:
        path = Path(__file__).parents[1] / "data" / "example_usage_priors.json"
        tracker = OpponentTracker("garchomp", UsagePriorStore.from_json(path))
        snapshot = tracker.observe_move("swordsdance", BattleObservation.BOOST)
        self.assertEqual(snapshot.move_beliefs["swordsdance"], 1.0)
        self.assertEqual(snapshot.current_strategy, "setup")
        self.assertAlmostEqual(sum(snapshot.strategy_beliefs.values()), 1.0)
