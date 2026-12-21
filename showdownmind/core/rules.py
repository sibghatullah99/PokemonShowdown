"""Shared rules for arena and tournament battles."""

from showdownmind.core.types import Action, BattleState, Combatant

MAX_HP = 240
ACTIONS = (
    Action("quick", expected_damage=16, accuracy=1.0, priority=1),
    Action("heavy", expected_damage=34, accuracy=0.75),
    Action("precise", expected_damage=25, accuracy=0.92),
)


def battle_states(
    turn: int, names: tuple[str, str], hp: tuple[int, int], battle_id: str
) -> tuple[BattleState, BattleState]:
    """Show each player the board before either move resolves."""
    first = Combatant(names[0], hp[0], MAX_HP)
    second = Combatant(names[1], hp[1], MAX_HP)
    return (
        BattleState(turn, first, second, ACTIONS, f"{battle_id}-a"),
        BattleState(turn, second, first, ACTIONS, f"{battle_id}-b"),
    )


def damage(move: Action, roll: float) -> int:
    return round(move.expected_damage) if roll <= move.accuracy else 0
