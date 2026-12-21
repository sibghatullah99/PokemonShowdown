"""Hidden Markov Model for the opponent's high-level battle plan."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class Strategy(str, Enum):
    STALL = "stall"
    SETUP = "setup"
    OFFENSE = "offense"


class BattleObservation(str, Enum):
    RECOVERY = "recovery"
    STATUS_MOVE = "status_move"
    BOOST = "boost"
    ATTACK = "attack"
    SWITCH = "switch"


def _distribution(values: Mapping[Strategy, float], *, label: str) -> dict[Strategy, float]:
    if set(values) != set(Strategy):
        raise ValueError(f"{label} must specify every strategy")
    if any(value < 0 for value in values.values()):
        raise ValueError(f"{label} cannot contain negative probabilities")
    total = sum(values.values())
    if total <= 0:
        raise ValueError(f"{label} must have positive probability mass")
    return {state: value / total for state, value in values.items()}


@dataclass(frozen=True, slots=True)
class HMMParameters:
    initial: Mapping[Strategy, float]
    transition: Mapping[Strategy, Mapping[Strategy, float]]
    emission: Mapping[Strategy, Mapping[BattleObservation, float]]

    def __post_init__(self) -> None:
        _distribution(self.initial, label="initial distribution")
        if set(self.transition) != set(Strategy) or set(self.emission) != set(Strategy):
            raise ValueError("transition and emission tables need every strategy")
        for state in Strategy:
            _distribution(self.transition[state], label=f"transition row {state.value}")
            if set(self.emission[state]) != set(BattleObservation):
                raise ValueError(f"emission row {state.value} needs every observation")
            if any(value < 0 for value in self.emission[state].values()):
                raise ValueError("emission probabilities cannot be negative")
            if sum(self.emission[state].values()) <= 0:
                raise ValueError("each emission row needs positive mass")


def default_hmm_parameters() -> HMMParameters:
    """Explainable teaching parameters; tune later against recorded battles."""
    return HMMParameters(
        initial={Strategy.STALL: 1 / 3, Strategy.SETUP: 1 / 3, Strategy.OFFENSE: 1 / 3},
        transition={
            Strategy.STALL: {Strategy.STALL: 0.80, Strategy.SETUP: 0.05, Strategy.OFFENSE: 0.15},
            Strategy.SETUP: {Strategy.STALL: 0.10, Strategy.SETUP: 0.75, Strategy.OFFENSE: 0.15},
            Strategy.OFFENSE: {Strategy.STALL: 0.10, Strategy.SETUP: 0.10, Strategy.OFFENSE: 0.80},
        },
        emission={
            Strategy.STALL: {
                BattleObservation.RECOVERY: 0.45, BattleObservation.STATUS_MOVE: 0.25,
                BattleObservation.BOOST: 0.05, BattleObservation.ATTACK: 0.10,
                BattleObservation.SWITCH: 0.15,
            },
            Strategy.SETUP: {
                BattleObservation.RECOVERY: 0.05, BattleObservation.STATUS_MOVE: 0.10,
                BattleObservation.BOOST: 0.55, BattleObservation.ATTACK: 0.20,
                BattleObservation.SWITCH: 0.10,
            },
            Strategy.OFFENSE: {
                BattleObservation.RECOVERY: 0.05, BattleObservation.STATUS_MOVE: 0.05,
                BattleObservation.BOOST: 0.10, BattleObservation.ATTACK: 0.65,
                BattleObservation.SWITCH: 0.15,
            },
        },
    )


class StrategyHMM:
    """Forward-filtering HMM that returns P(strategy | observations so far)."""

    def __init__(self, parameters: HMMParameters | None = None) -> None:
        self.parameters = parameters or default_hmm_parameters()
        self._belief = _distribution(self.parameters.initial, label="initial distribution")

    @property
    def probabilities(self) -> dict[Strategy, float]:
        return dict(self._belief)

    @property
    def most_likely(self) -> tuple[Strategy, float]:
        return max(self._belief.items(), key=lambda item: item[1])

    def observe(self, observation: BattleObservation) -> dict[Strategy, float]:
        predicted = {
            destination: sum(
                self._belief[source] * self.parameters.transition[source][destination]
                for source in Strategy
            )
            for destination in Strategy
        }
        unnormalised = {
            state: predicted[state] * self.parameters.emission[state][observation] for state in Strategy
        }
        self._belief = _distribution(unnormalised, label="forward belief")
        return self.probabilities

