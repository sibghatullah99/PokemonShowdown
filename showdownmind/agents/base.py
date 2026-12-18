"""Common protocol for every current and future ShowdownMind agent."""

from __future__ import annotations

from abc import ABC, abstractmethod

from showdownmind.core.types import Action, BattleState, Decision


class Agent(ABC):
    """A swappable policy that makes one legal decision per turn."""

    name: str

    @abstractmethod
    def choose_action(self, state: BattleState) -> Decision:
        """Return one action from `state.legal_actions`."""

    def observe_opponent_action(self, action: Action) -> None:
        """Receive an opponent move after a turn; stateless agents can ignore it."""

