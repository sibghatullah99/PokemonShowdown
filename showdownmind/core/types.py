"""Minimal, framework-independent representation of a decision turn.

This is intentionally smaller than a complete Pokemon battle. It is the testable
contract used by our AI engines; Milestone 6 will populate it from poke-env.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping


class ActionKind(str, Enum):
    MOVE = "move"
    SWITCH = "switch"


@dataclass(frozen=True, slots=True)
class Action:
    """A legal choice the agent may send to the battle adapter."""

    identifier: str
    kind: ActionKind = ActionKind.MOVE
    expected_damage: float = 0.0
    accuracy: float = 1.0
    priority: int = 0

    @property
    def expected_value(self) -> float:
        """Damage adjusted for accuracy; used only by the baseline agent."""
        return self.expected_damage * self.accuracy


@dataclass(frozen=True, slots=True)
class Combatant:
    name: str
    hp: int
    max_hp: int
    status: str | None = None
    boosts: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.max_hp <= 0:
            raise ValueError("max_hp must be positive")
        if not 0 <= self.hp <= self.max_hp:
            raise ValueError("hp must be between zero and max_hp")

    @property
    def hp_fraction(self) -> float:
        return self.hp / self.max_hp


@dataclass(frozen=True, slots=True)
class BattleState:
    """Information visible to the player when it must choose an action."""

    turn: int
    active: Combatant
    opponent: Combatant
    legal_actions: tuple[Action, ...]
    battle_id: str = "offline"

    def __post_init__(self) -> None:
        if self.turn < 1:
            raise ValueError("turn must start at 1")
        if not self.legal_actions:
            raise ValueError("a decision state must contain at least one legal action")
        identifiers = [action.identifier for action in self.legal_actions]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("legal action identifiers must be unique")


@dataclass(frozen=True, slots=True)
class Decision:
    """An action plus data the dashboard and experiment logger can display."""

    action: Action
    rationale: str
    probabilities: Mapping[str, float] = field(default_factory=dict)
    metrics: Mapping[str, float | int] = field(default_factory=dict)
    context: Mapping[str, object] = field(default_factory=dict)

