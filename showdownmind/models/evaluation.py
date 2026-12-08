"""Hand-crafted, inspectable position evaluation for Milestone 2."""

from __future__ import annotations

from dataclasses import dataclass

from showdownmind.core.types import Combatant


@dataclass(frozen=True, slots=True)
class EvaluationWeights:
    hp: float = 70.0
    status: float = 8.0
    boosts: float = 1.5


class PositionEvaluator:
    """Scores a visible position from the player's perspective.

    Positive values favour us; negative values favour the opponent. Later TD
    learning will tune these same feature weights instead of replacing the
    evaluator interface.
    """

    _harmful_statuses = frozenset({"brn", "par", "psn", "tox", "slp", "frz"})

    def __init__(self, weights: EvaluationWeights | None = None) -> None:
        self.weights = weights or EvaluationWeights()

    def evaluate(self, player: Combatant, opponent: Combatant) -> float:
        if opponent.hp == 0 and player.hp == 0:
            return 0.0
        if opponent.hp == 0:
            return 1_000.0
        if player.hp == 0:
            return -1_000.0

        hp_feature = player.hp_fraction - opponent.hp_fraction
        status_feature = self._status_value(opponent) - self._status_value(player)
        boost_feature = sum(player.boosts.values()) - sum(opponent.boosts.values())
        return (
            self.weights.hp * hp_feature
            + self.weights.status * status_feature
            + self.weights.boosts * boost_feature
        )

    def feature_breakdown(self, player: Combatant, opponent: Combatant) -> dict[str, float]:
        """Return display-ready feature contributions for the future dashboard."""
        if player.hp == 0 or opponent.hp == 0:
            return {"terminal": self.evaluate(player, opponent)}
        return {
            "hp": self.weights.hp * (player.hp_fraction - opponent.hp_fraction),
            "status": self.weights.status
            * (self._status_value(opponent) - self._status_value(player)),
            "boosts": self.weights.boosts
            * (sum(player.boosts.values()) - sum(opponent.boosts.values())),
        }

    def _status_value(self, combatant: Combatant) -> float:
        return float(combatant.status in self._harmful_statuses)

