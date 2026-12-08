"""A reproducible random baseline."""

from __future__ import annotations

import random

from showdownmind.agents.base import Agent
from showdownmind.core.types import BattleState, Decision


class RandomAgent(Agent):
    name = "Random"

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    def choose_action(self, state: BattleState) -> Decision:
        action = self._rng.choice(state.legal_actions)
        probability = 1 / len(state.legal_actions)
        return Decision(
            action=action,
            rationale=f"Random baseline selected {action.identifier} from legal actions.",
            probabilities={candidate.identifier: probability for candidate in state.legal_actions},
        )

