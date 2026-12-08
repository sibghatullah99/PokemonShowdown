"""Mixed-strategy player for a simultaneous Pokemon turn."""

from __future__ import annotations

import random
from typing import Callable

from showdownmind.agents.base import Agent
from showdownmind.agents.expectiminimax import OpponentActionProvider
from showdownmind.core.types import Action, BattleState, Decision
from showdownmind.models.matrix_game import PayoffMatrix, ZeroSumNashSolver


PayoffFunction = Callable[[BattleState, Action, Action], float]


def expected_damage_difference(_state: BattleState, ours: Action, theirs: Action) -> float:
    """Milestone 3 default payoff; later models can supply a richer function."""
    return ours.expected_value - theirs.expected_value


class NashAgent(Agent):
    """Solve a turn's zero-sum payoff matrix, then sample its safe strategy."""

    name = "Nash Mixed-Strategy"

    def __init__(
        self,
        *,
        opponent_action_provider: OpponentActionProvider | None = None,
        payoff_function: PayoffFunction = expected_damage_difference,
        seed: int | None = None,
        solver: ZeroSumNashSolver | None = None,
    ) -> None:
        self.opponent_action_provider = opponent_action_provider or (lambda state: state.legal_actions)
        self.payoff_function = payoff_function
        self._rng = random.Random(seed)
        self.solver = solver or ZeroSumNashSolver()

    def choose_action(self, state: BattleState) -> Decision:
        opponent_actions = self.opponent_action_provider(state)
        if not opponent_actions:
            raise ValueError("opponent action provider must return at least one action")
        matrix = PayoffMatrix(
            row_labels=tuple(action.identifier for action in state.legal_actions),
            column_labels=tuple(action.identifier for action in opponent_actions),
            values=tuple(
                tuple(self.payoff_function(state, ours, theirs) for theirs in opponent_actions)
                for ours in state.legal_actions
            ),
        )
        solution = self.solver.solve(matrix)
        selected_index = self._sample_index(solution.row_strategy)
        action = state.legal_actions[selected_index]
        probabilities = dict(zip(matrix.row_labels, solution.row_strategy))
        return Decision(
            action=action,
            rationale=(
                f"Nash solver chose {action.identifier} from an equilibrium mixed strategy "
                f"(game value {solution.value:.1f})."
            ),
            probabilities=probabilities,
            metrics={"game_value": round(solution.value, 3), "support_size": sum(p > 1e-8 for p in solution.row_strategy)},
            context={
                "payoff_rows": matrix.row_labels,
                "payoff_columns": matrix.column_labels,
                "payoff_values": matrix.values,
                "opponent_probabilities": dict(zip(matrix.column_labels, solution.column_strategy)),
                "solver": solution.solver,
            },
        )

    def _sample_index(self, probabilities: tuple[float, ...]) -> int:
        threshold = self._rng.random()
        cumulative = 0.0
        for index, probability in enumerate(probabilities):
            cumulative += probability
            if threshold <= cumulative:
                return index
        return len(probabilities) - 1  # floating-point safety net
