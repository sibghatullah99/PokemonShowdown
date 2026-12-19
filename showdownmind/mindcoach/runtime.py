"""Vesper agent for the three-attack simulator."""

from time import perf_counter

from showdownmind.agents.base import Agent
from showdownmind.core.types import Action, BattleState, Decision
from showdownmind.mindcoach.inference import REPORT, WEIGHTS, ModelError, decoder, model
from showdownmind.mindcoach.prompts import KEYS, prompt

NAME = "Vesper"


def installed():
    if not WEIGHTS.is_file() or not REPORT.is_file():
        return False
    try:
        decoder()
    except ModelError:
        return False
    return True


class MindCoach(Agent):
    name = NAME

    def __init__(self):
        self.last = "none"

    def observe_opponent_action(self, action: Action):
        self.last = action.identifier

    def choose_action(self, state: BattleState) -> Decision:
        moves = {a.identifier: a for a in state.legal_actions}
        if not moves.keys() <= set(KEYS):
            raise ValueError("Vesper supports the three arena attacks only.")
        started = perf_counter()
        scores = model.ask(prompt=prompt(state.active.hp, state.opponent.hp, self.last))
        allowed = {k: p for k, p in zip(KEYS, scores, strict=True) if k in moves}
        total = sum(allowed.values())
        probs = {k: v / total if total else 1 / len(allowed) for k, v in allowed.items()}
        choice = moves[max(probs, key=probs.get)]
        can_ko = choice.expected_damage >= state.opponent.hp
        reason = "A hit can finish this turn." if can_ko else "A hit leaves the rival standing."
        return Decision(
            choice,
            f"Vesper ranked {choice.identifier} first at {state.opponent.hp} rival HP. "
            f"{choice.accuracy:.0%} accuracy. {reason}",
            probs,
            {"model_ms": round((perf_counter() - started) * 1000, 3)},
            {"previous_enemy_move": self.last},
        )
