import unittest

from showdownmind.learning.td_selfplay import Episode, LinearValueFunction, SelfPlayTrainer, TDLambdaLearner, extract_features
from showdownmind.core.types import Combatant


class TDLambdaTests(unittest.TestCase):
    def test_feature_extraction_rewards_our_hp_advantage(self) -> None:
        features = extract_features(Combatant("Us", 90, 100), Combatant("Them", 10, 100, "brn"))
        self.assertGreater(features["hp_advantage"], 0)
        self.assertGreater(features["status_advantage"], 0)

    def test_terminal_win_increases_value_of_winning_state(self) -> None:
        learner = TDLambdaLearner(LinearValueFunction(), alpha=0.5, gamma=1.0, trace_lambda=0.0)
        winning = {"bias": 1.0, "hp_advantage": 0.8}
        episode = Episode(states=(winning, {"bias": 0.0}), rewards=(1.0,))
        learner.train_episode(episode)
        self.assertGreater(learner.value_function.evaluate(winning), 0)

    def test_trainer_reports_replayable_training_metrics(self) -> None:
        learner = TDLambdaLearner(alpha=0.1)
        episode = Episode(states=({"bias": 1.0}, {"bias": 0.0}), rewards=(1.0,))
        metrics = SelfPlayTrainer(learner).train(lambda: episode, episodes=3)
        self.assertEqual(metrics["episodes"], 3.0)
        self.assertEqual(metrics["transitions"], 3.0)

    def test_episode_requires_next_state_for_each_reward(self) -> None:
        with self.assertRaises(ValueError):
            Episode(states=({"bias": 1.0},), rewards=(1.0,))
