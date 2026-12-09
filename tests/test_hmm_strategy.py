import unittest

from showdownmind.models.hmm_strategy import BattleObservation, Strategy, StrategyHMM


class StrategyHMMTests(unittest.TestCase):
    def test_attack_observation_favours_offense(self) -> None:
        hmm = StrategyHMM()
        beliefs = hmm.observe(BattleObservation.ATTACK)
        self.assertAlmostEqual(sum(beliefs.values()), 1.0)
        self.assertEqual(hmm.most_likely[0], Strategy.OFFENSE)

    def test_boost_observation_favours_setup(self) -> None:
        hmm = StrategyHMM()
        hmm.observe(BattleObservation.BOOST)
        self.assertEqual(hmm.most_likely[0], Strategy.SETUP)

