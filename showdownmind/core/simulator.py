"""Small deterministic simulator used only for offline tests and demos.

It is not a replacement for the Pokemon Showdown battle engine.
"""

from __future__ import annotations

from dataclasses import replace

from showdownmind.core.types import BattleState


def apply_damage_action(state: BattleState, action_id: str) -> BattleState:
    """Apply one selected move's expected damage to the visible opponent."""
    action = next((item for item in state.legal_actions if item.identifier == action_id), None)
    if action is None:
        raise ValueError(f"{action_id!r} is not legal in this state")
    remaining_hp = max(0, round(state.opponent.hp - action.expected_value))
    return replace(
        state,
        turn=state.turn + 1,
        opponent=replace(state.opponent, hp=remaining_hp),
    )

