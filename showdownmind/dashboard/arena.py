"""State for one seeded dashboard match, including the decisions behind each turn."""

from dataclasses import dataclass
from random import Random

from showdownmind.core.types import Action, BattleState, Combatant, Decision
from showdownmind.experiments.tournament import default_roster

MAX_HP = 240
TURN_LIMIT = 50
ACTIONS = (
    Action("quick", expected_damage=16, accuracy=1.0, priority=1),
    Action("heavy", expected_damage=34, accuracy=0.75),
    Action("precise", expected_damage=25, accuracy=0.92),
)
MOVES = {"quick": "Quick Jab", "heavy": "Power Strike", "precise": "Sure Shot"}
ROSTER = {spec.name: spec for spec in default_roster()}


@dataclass(frozen=True)
class Matchup:
    species: tuple[str, str] = ("Pikachu", "Garchomp")
    engines: tuple[str, str] = ("Expectiminimax", "Max-Damage")
    seed: int = 42


@dataclass(frozen=True)
class Turn:
    number: int
    decisions: tuple[Decision, Decision]
    damage: tuple[int, int]
    hp: tuple[int, int]


class Arena:
    def __init__(self, matchup: Matchup = Matchup()) -> None:
        self.matchup = matchup
        self.turns: list[Turn] = []
        self._rng = Random(matchup.seed)
        first, second = matchup.engines
        self._agents = (
            ROSTER[first].factory(matchup.seed ^ 0xA5A5),
            ROSTER[second].factory(matchup.seed ^ 0x5A5A),
        )

    @property
    def hp(self) -> tuple[int, int]:
        return self.turns[-1].hp if self.turns else (MAX_HP, MAX_HP)

    @property
    def ended(self) -> bool:
        return 0 in self.hp or len(self.turns) >= TURN_LIMIT

    def _roll(self, move: Action) -> int:
        return round(move.expected_damage) if self._rng.random() <= move.accuracy else 0

    def advance(self) -> None:
        if self.ended:
            return
        turn = len(self.turns) + 1
        hp_a, hp_b = self.hp
        a = Combatant(self.matchup.species[0], hp_a, MAX_HP)
        b = Combatant(self.matchup.species[1], hp_b, MAX_HP)
        first, second = self._agents
        key = f"arena-{self.matchup.seed}"
        # Both policies see the same pre-turn state before either learns the other's move.
        left = first.choose_action(BattleState(turn, a, b, ACTIONS, f"{key}-a"))
        right = second.choose_action(BattleState(turn, b, a, ACTIONS, f"{key}-b"))
        first.observe_opponent_action(right.action)
        second.observe_opponent_action(left.action)
        damage_a, damage_b = self._roll(left.action), self._roll(right.action)
        hp = max(0, hp_a - damage_b), max(0, hp_b - damage_a)
        self.turns.append(Turn(turn, (left, right), (damage_a, damage_b), hp))

    def finish(self) -> None:
        while not self.ended:
            self.advance()
