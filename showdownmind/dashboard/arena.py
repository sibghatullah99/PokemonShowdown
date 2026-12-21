"""Track decisions and rolls for one seeded match."""

from dataclasses import dataclass
from random import Random
from uuid import uuid4

from showdownmind.core.rules import ACTIONS, MAX_HP, battle_states, damage
from showdownmind.core.types import Action, Decision
from showdownmind.experiments.tournament import AgentSpec, default_roster
from showdownmind.mindcoach.runtime import NAME, MindCoach

TURN_LIMIT = 50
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

    def _auto_move(self) -> Action:
        # Take the most accurate knockout when one is available.
        finishers = [move for move in ACTIONS if move.expected_damage >= self.hp[1]]
        if finishers:
            return max(finishers, key=lambda move: move.accuracy)
        quick, heavy, precise = ACTIONS
        combo = (quick, precise, heavy, heavy, precise, heavy)
        return combo[len(self.turns) % len(combo)]

    def advance(self, move: Action | None = None, *, assist: bool = False) -> None:
        if self.ended:
            return
        if assist and self.human:
            if move is not None:
                raise ValueError("Automatic play cannot override a manual attack.")
            move = self._auto_move()
        if (self.human and move not in ACTIONS) or (not self.human and move is not None):
            raise ValueError("Choose one legal attack in player mode only.")
        turn = len(self.turns) + 1
        hp_a, hp_b = self.hp
        first, second = self._agents
        state_a, state_b = battle_states(
            turn, self.matchup.species, self.hp, f"arena-{self.matchup.seed}"
        )
        if first is None:
            right = second.choose_action(state_b)
            author = "Auto play" if assist else "You"
            left = Decision(
                move, f"{author} chose {move.identifier} at {move.accuracy:.0%} accuracy."
            )
        elif self.matchup.engines[1] == NAME:
            # Ask Vesper first so retries keep the same random sequence.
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
