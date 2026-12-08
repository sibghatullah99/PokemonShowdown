"""Greedy baseline: choose the legal action with greatest expected damage."""

from __future__ import annotations

from showdownmind.agents.base import Agent
from showdownmind.core.types import BattleState, Decision


class MaxDamageAgent(Agent):
    name = "Max-Damage"

    def choose_action(self, state: BattleState) -> Decision:
        # max preserves first action on a tie, making experiments deterministic.
        action = max(state.legal_actions, key=lambda candidate: candidate.expected_value)
        return Decision(
            action=action,
            rationale=(
                f"{action.identifier} has the greatest expected damage "
                f"({action.expected_damage:.1f} x {action.accuracy:.2f} accuracy)."
            ),
            metrics={"expected_damage": action.expected_value},
        )

