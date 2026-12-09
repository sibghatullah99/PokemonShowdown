"""Linear TD(lambda) learning from reproducible self-play trajectories."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Sequence

from showdownmind.core.types import Combatant


FeatureVector = Mapping[str, float]


def extract_features(player: Combatant, opponent: Combatant) -> dict[str, float]:
    """Feature vector shared conceptually with the hand-built evaluator."""
    harmful = {"brn", "par", "psn", "tox", "slp", "frz"}
    return {
        "bias": 1.0,
        "hp_advantage": player.hp_fraction - opponent.hp_fraction,
        "status_advantage": float(opponent.status in harmful) - float(player.status in harmful),
        "boost_advantage": (sum(player.boosts.values()) - sum(opponent.boosts.values())) / 6.0,
    }


@dataclass(slots=True)
class LinearValueFunction:
    """V(s) = w dot phi(s), with serializable named weights."""

    weights: dict[str, float] = field(default_factory=dict)

    def evaluate(self, features: FeatureVector) -> float:
        return sum(self.weights.get(name, 0.0) * value for name, value in features.items())

    def as_dict(self) -> dict[str, float]:
        return dict(self.weights)

    def save(self, path: str | Path) -> None:
        """Save learned weights as a human-readable, versionable JSON artifact."""
        Path(path).write_text(json.dumps(self.weights, indent=2, sort_keys=True), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "LinearValueFunction":
        weights = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(weights, dict) or not all(isinstance(value, (int, float)) for value in weights.values()):
            raise ValueError("weight file must contain a JSON object of numeric values")
        return cls({str(name): float(value) for name, value in weights.items()})


@dataclass(frozen=True, slots=True)
class Episode:
    """States before/after each action and the reward received on that action."""

    states: tuple[FeatureVector, ...]
    rewards: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.states) != len(self.rewards) + 1:
            raise ValueError("an episode needs one more state than rewards")


class TDLambdaLearner:
    """On-policy TD(lambda) with accumulating eligibility traces."""

    def __init__(
        self,
        value_function: LinearValueFunction | None = None,
        *,
        alpha: float = 0.05,
        gamma: float = 0.95,
        trace_lambda: float = 0.7,
    ) -> None:
        if not 0 < alpha <= 1 or not 0 <= gamma <= 1 or not 0 <= trace_lambda <= 1:
            raise ValueError("alpha must be in (0, 1]; gamma and lambda must be in [0, 1]")
        self.value_function = value_function or LinearValueFunction()
        self.alpha = alpha
        self.gamma = gamma
        self.trace_lambda = trace_lambda

    def train_episode(self, episode: Episode) -> tuple[float, ...]:
        traces: dict[str, float] = {}
        deltas: list[float] = []
        for index, reward in enumerate(episode.rewards):
            state = episode.states[index]
            next_state = episode.states[index + 1]
            current_value = self.value_function.evaluate(state)
            next_value = 0.0 if index == len(episode.rewards) - 1 else self.value_function.evaluate(next_state)
            delta = reward + self.gamma * next_value - current_value
            deltas.append(delta)
            for feature in set(traces) | set(state):
                traces[feature] = self.gamma * self.trace_lambda * traces.get(feature, 0.0) + state.get(feature, 0.0)
            for feature, trace in traces.items():
                self.value_function.weights[feature] = self.value_function.weights.get(feature, 0.0) + self.alpha * delta * trace
        return tuple(deltas)


class SelfPlayTrainer:
    """Run a supplied deterministic or live self-play episode factory."""

    def __init__(self, learner: TDLambdaLearner) -> None:
        self.learner = learner

    def train(self, episode_factory: Callable[[], Episode], episodes: int) -> dict[str, float]:
        if episodes < 1:
            raise ValueError("episodes must be positive")
        absolute_delta_total = 0.0
        transition_count = 0
        for _ in range(episodes):
            deltas = self.learner.train_episode(episode_factory())
            absolute_delta_total += sum(abs(delta) for delta in deltas)
            transition_count += len(deltas)
        return {
            "episodes": float(episodes),
            "transitions": float(transition_count),
            "mean_absolute_td_error": absolute_delta_total / transition_count if transition_count else 0.0,
        }
