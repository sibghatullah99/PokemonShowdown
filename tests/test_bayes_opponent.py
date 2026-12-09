import unittest
from pathlib import Path

from showdownmind.models.bayes_opponent import BayesianBelief, UsagePriorStore


class BayesianBeliefTests(unittest.TestCase):
    def test_soft_evidence_updates_and_normalises_posterior(self) -> None:
        belief = BayesianBelief({"scarf": 0.75, "leftovers": 0.25})
        posterior = belief.update({"scarf": 0.2, "leftovers": 0.8})
        self.assertAlmostEqual(sum(posterior.values()), 1.0)
        self.assertGreater(posterior["leftovers"], posterior["scarf"])

    def test_revealed_evidence_becomes_certain(self) -> None:
        belief = BayesianBelief({"earthquake": 0.6, "stealthrock": 0.4})
        posterior = belief.observe_revealed("stealthrock")
        self.assertEqual(posterior, {"earthquake": 0.0, "stealthrock": 1.0})

    def test_usage_store_loads_json(self) -> None:
        path = Path(__file__).parents[1] / "data" / "example_usage_priors.json"
        store = UsagePriorStore.from_json(path)
        self.assertEqual(store.for_species("GARCHOMP").moves["earthquake"], 0.40)

