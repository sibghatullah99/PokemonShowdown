"""State for one seeded dashboard match, including the decisions behind each turn."""

from dataclasses import dataclass
from random import Random
from uuid import uuid4

from showdownmind.core.types import Action, BattleState, Combatant, Decision
from showdownmind.experiments.tournament import AgentSpec, default_roster
from showdownmind.mindcoach.runtime import NAME, MindCoach

MAX_HP = 240
TURN_LIMIT = 50
ACTIONS = (
    Action("quick", expected_damage=16, accuracy=1.0, priority=1),
    Action("heavy", expected_damage=34, accuracy=0.75),
    Action("precise", expected_damage=25, accuracy=0.92),
)
MOVES = {"quick": "Quick Jab", "heavy": "Power Strike", "precise": "Sure Shot"}
ROSTER = {spec.name: spec for spec in default_roster()}
ROSTER[NAME] = AgentSpec(NAME, lambda _: MindCoach())
HUMAN = "You"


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
    rolls: tuple[float, float]

    def alternate_hp(self, before: tuple[int, int], move: Action) -> int:
        """Replay P1's roll against a different accuracy threshold."""
        return max(0, before[1] - damage(move, self.rolls[0]))


def damage(move: Action, roll: float) -> int:
    return round(move.expected_damage) if roll <= move.accuracy else 0


class Arena:
    def __init__(self, matchup: Matchup = Matchup()) -> None:
        self.matchup = matchup
        self.id = uuid4().hex
        self.turns: list[Turn] = []
        self._rng = Random(matchup.seed)
        first, second = matchup.engines
        self._agents = (
            None if first == HUMAN else ROSTER[first].factory(matchup.seed ^ 0xA5A5),
            ROSTER[second].factory(matchup.seed ^ 0x5A5A),
        )

    @property
    def hp(self) -> tuple[int, int]:
        return self.turns[-1].hp if self.turns else (MAX_HP, MAX_HP)

    @property
    def ended(self) -> bool:
        return 0 in self.hp or len(self.turns) >= TURN_LIMIT

    @property
    def human(self) -> bool:
        return self._agents[0] is None

    def advance(self, move: Action | None = None, *, assist: bool = False) -> None:
        if self.ended:
            return
        if assist and self.human:
            if move is not None:
                raise ValueError("Automatic play cannot override a manual attack.")
            # Take the safest available knockout, otherwise alternate ranged
            # and heavy attacks with a quick opener. Never inspect future rolls.
            finishers = [a for a in ACTIONS if a.expected_damage >= self.hp[1]]
            combo = (0, 2, 1, 1, 2, 1)
            move = (
                max(finishers, key=lambda a: a.accuracy)
                if finishers
                else ACTIONS[combo[len(self.turns) % len(combo)]]
            )
        if (self.human and move not in ACTIONS) or (not self.human and move is not None):
            raise ValueError("Choose one legal attack in player mode only.")
        turn = len(self.turns) + 1
        hp_a, hp_b = self.hp
        a = Combatant(self.matchup.species[0], hp_a, MAX_HP)
        b = Combatant(self.matchup.species[1], hp_b, MAX_HP)
        first, second = self._agents
        key = f"arena-{self.matchup.seed}"
        # Both policies see the same pre-turn state before either learns the other's move.
        # Query the optional model first, so a failed request cannot advance a
        # seeded opponent's RNG. No current player input is part of either state.
        state_a = BattleState(turn, a, b, ACTIONS, f"{key}-a")
        state_b = BattleState(turn, b, a, ACTIONS, f"{key}-b")
        if first is None:
            right = second.choose_action(state_b)
            author = "Auto play" if assist else "You"
            left = Decision(
                move, f"{author} chose {move.identifier} at {move.accuracy:.0%} accuracy."
            )
        elif self.matchup.engines[1] == NAME:
            right = second.choose_action(state_b)
            left = first.choose_action(state_a)
        else:
            left = first.choose_action(state_a)
            right = second.choose_action(state_b)
        if first is not None:
            first.observe_opponent_action(right.action)
        second.observe_opponent_action(left.action)
        rolls = self._rng.random(), self._rng.random()
        damage_a, damage_b = damage(left.action, rolls[0]), damage(right.action, rolls[1])
        hp = max(0, hp_a - damage_b), max(0, hp_b - damage_a)
        self.turns.append(Turn(turn, (left, right), (damage_a, damage_b), hp, rolls))

    def finish(self) -> None:
        if self.human:
            raise ValueError("Player matches need a move on each turn.")
        while not self.ended:
            self.advance()
