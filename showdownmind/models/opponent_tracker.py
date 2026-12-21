"""One dashboard-ready facade around the Bayesian and HMM models."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from showdownmind.models.bayes_opponent import BayesianOpponentModel, UsagePriorStore
from showdownmind.models.hmm_strategy import BattleObservation, StrategyHMM


@dataclass(frozen=True, slots=True)
class OpponentSnapshot:
    move_beliefs: Mapping[str, float]
    item_beliefs: Mapping[str, float]
    strategy_beliefs: Mapping[str, float]
    current_strategy: str


class OpponentTracker:
    """Update hidden-information models and expose JSON/dashboard-ready beliefs."""

    def __init__(self, species: str, usage_priors: UsagePriorStore) -> None:
        self.species = species
        self.bayes = BayesianOpponentModel(usage_priors.for_species(species))
        self.hmm = StrategyHMM()

    def observe_move(self, move: str, strategy_observation: BattleObservation) -> OpponentSnapshot:
        self.bayes.observe_move(move)
        self.hmm.observe(strategy_observation)
        return self.snapshot()

    def observe_item(self, item: str) -> OpponentSnapshot:
        self.bayes.observe_item(item)
        return self.snapshot()

    def observe_strategy_event(self, observation: BattleObservation) -> OpponentSnapshot:
        self.hmm.observe(observation)
        return self.snapshot()

    def snapshot(self) -> OpponentSnapshot:
        strategy, _probability = self.hmm.most_likely
        return OpponentSnapshot(
            move_beliefs=self.bayes.moves.probabilities,
            item_beliefs=self.bayes.items.probabilities,
            strategy_beliefs={state.value: value for state, value in self.hmm.probabilities.items()},
            current_strategy=strategy.value,
        )

