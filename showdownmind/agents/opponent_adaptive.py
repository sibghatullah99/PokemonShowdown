"""Track the opponent's move choices."""

from __future__ import annotations

import math
from collections import Counter

from showdownmind.agents.base import Agent
from showdownmind.core.types import Action, BattleState, Decision


class OpponentAdaptiveAgent(Agent):
    """Adjust risk based on predicted damage and remaining HP."""

    name = "Opponent-Adaptive"

    def __init__(self) -> None:
        self._opponent_moves: Counter[str] = Counter()

    def observe_opponent_action(self, action: Action) -> None:
        self._opponent_moves[action.identifier] += 1

    def choose_action(self, state: BattleState) -> Decision:
        actions = state.legal_actions
        prior_mean = sum(action.expected_value for action in actions) / len(actions)
        observed = sum(self._opponent_moves.values())
        smoothing = 1.0
        probabilities = {
            action.identifier: (self._opponent_moves[action.identifier] + smoothing)
            / (observed + smoothing * len(actions))
            for action in actions
        }
        predicted_incoming = sum(
            probabilities[action.identifier] * action.expected_value for action in actions
        )
        confidence = observed / (observed + len(actions))
        predicted_incoming = confidence * predicted_incoming + (1 - confidence) * prior_mean

        urgency = min(1.0, predicted_incoming / max(1, state.active.hp))
        # Take more risks as incoming damage rises.
        risk_penalty = 0.25 - 0.8 * urgency
        scores = {
            action.identifier: action.expected_value
            - risk_penalty * (action.expected_damage - action.expected_value)
            for action in actions
        }
        selected = max(actions, key=lambda action: scores[action.identifier])
        best = max(scores.values())
        exp_scores = {key: math.exp((value - best) / 10) for key, value in scores.items()}
        score_total = sum(exp_scores.values())
        strategy = {key: value / score_total for key, value in exp_scores.items()}
        most_likely = max(probabilities, key=probabilities.get)
        return Decision(
            action=selected,
            rationale=(
                f"Opponent-adaptive policy has seen {observed} rival moves; it predicts "
                f"{most_likely} most often and estimates {predicted_incoming:.1f} incoming damage, "
                f"so it selected {selected.identifier} (risk score {scores[selected.identifier]:.1f})."
            ),
            probabilities=strategy,
            metrics={
                "observed_opponent_moves": observed,
                "predicted_incoming_damage": round(predicted_incoming, 3),
                "risk_penalty": round(risk_penalty, 3),
            },
            context={"opponent_move_probabilities": probabilities, "action_scores": scores},
        )
