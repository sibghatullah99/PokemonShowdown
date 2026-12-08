"""Zero-sum matrix-game representation and equilibrium solver.

SciPy's linear programming solver is used when it is installed. A small support
enumeration solver is included so the course project and its tests remain
runnable without external packages. The fallback is appropriate for the small
(usually <= 4 x 4) move matrices used by this project, not huge games.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import isclose
from typing import Sequence


_TOLERANCE = 1e-8


@dataclass(frozen=True, slots=True)
class PayoffMatrix:
    """Rows are our actions, columns are opponent actions, values favour us."""

    row_labels: tuple[str, ...]
    column_labels: tuple[str, ...]
    values: tuple[tuple[float, ...], ...]

    def __post_init__(self) -> None:
        if not self.row_labels or not self.column_labels:
            raise ValueError("a payoff matrix needs at least one row and column")
        if len(self.values) != len(self.row_labels):
            raise ValueError("every row label needs a payoff row")
        if any(len(row) != len(self.column_labels) for row in self.values):
            raise ValueError("every payoff row must match the number of columns")
        if len(set(self.row_labels)) != len(self.row_labels):
            raise ValueError("row labels must be unique")
        if len(set(self.column_labels)) != len(self.column_labels):
            raise ValueError("column labels must be unique")


@dataclass(frozen=True, slots=True)
class NashSolution:
    row_strategy: tuple[float, ...]
    column_strategy: tuple[float, ...]
    value: float
    solver: str


class ZeroSumNashSolver:
    """Solve a finite, two-player zero-sum game."""

    def solve(self, game: PayoffMatrix) -> NashSolution:
        scipy_solution = self._solve_with_scipy(game)
        return scipy_solution or self._solve_by_support_enumeration(game)

    def _solve_with_scipy(self, game: PayoffMatrix) -> NashSolution | None:
        """Use LP if the optional scientific dependency is available."""
        try:
            from scipy.optimize import linprog  # type: ignore[import-not-found]
        except ImportError:
            return None

        rows, columns = len(game.row_labels), len(game.column_labels)
        # max v, subject to A^T p >= v, sum(p)=1, p>=0.
        objective = [0.0] * rows + [-1.0]
        inequalities = [
            [-game.values[row][column] for row in range(rows)] + [1.0]
            for column in range(columns)
        ]
        result = linprog(
            objective,
            A_ub=inequalities,
            b_ub=[0.0] * columns,
            A_eq=[[1.0] * rows + [0.0]],
            b_eq=[1.0],
            bounds=[(0, None)] * rows + [(None, None)],
            method="highs",
        )
        if not result.success:
            return None
        row_strategy = self._normalise(tuple(float(value) for value in result.x[:-1]))
        value = float(result.x[-1])
        # Solve the opponent's dual separately to expose both strategies.
        opponent = linprog(
            [0.0] * columns + [1.0],
            A_ub=[list(game.values[row]) + [-1.0] for row in range(rows)],
            b_ub=[0.0] * rows,
            A_eq=[[1.0] * columns + [0.0]],
            b_eq=[1.0],
            bounds=[(0, None)] * columns + [(None, None)],
            method="highs",
        )
        if not opponent.success:
            return None
        return NashSolution(
            row_strategy=row_strategy,
            column_strategy=self._normalise(tuple(float(value) for value in opponent.x[:-1])),
            value=value,
            solver="scipy-linprog",
        )

    def _solve_by_support_enumeration(self, game: PayoffMatrix) -> NashSolution:
        row_count, column_count = len(game.row_labels), len(game.column_labels)
        for support_size in range(1, min(row_count, column_count) + 1):
            for row_support in combinations(range(row_count), support_size):
                for column_support in combinations(range(column_count), support_size):
                    candidate = self._candidate_for_support(game, row_support, column_support)
                    if candidate is not None:
                        return candidate
        raise ValueError("could not find a Nash equilibrium for this payoff matrix")

    def _candidate_for_support(
        self, game: PayoffMatrix, rows: Sequence[int], columns: Sequence[int]
    ) -> NashSolution | None:
        size = len(rows)
        # A[I,J]^T p - v = 0, sum(p)=1
        player_system = [
            [game.values[row][column] for row in rows] + [-1.0] for column in columns
        ] + [[1.0] * size + [0.0]]
        # A[I,J] q - v = 0, sum(q)=1
        opponent_system = [
            [game.values[row][column] for column in columns] + [-1.0] for row in rows
        ] + [[1.0] * size + [0.0]]
        player_solution = _solve_linear_system(player_system, [0.0] * size + [1.0])
        opponent_solution = _solve_linear_system(opponent_system, [0.0] * size + [1.0])
        if player_solution is None or opponent_solution is None:
            return None
        player_probabilities, player_value = player_solution[:-1], player_solution[-1]
        opponent_probabilities, opponent_value = opponent_solution[:-1], opponent_solution[-1]
        if not isclose(player_value, opponent_value, abs_tol=1e-6):
            return None
        if any(probability < -_TOLERANCE for probability in player_probabilities + opponent_probabilities):
            return None

        full_player = [0.0] * len(game.row_labels)
        full_opponent = [0.0] * len(game.column_labels)
        for index, probability in zip(rows, player_probabilities):
            full_player[index] = max(0.0, probability)
        for index, probability in zip(columns, opponent_probabilities):
            full_opponent[index] = max(0.0, probability)

        # No unused action may improve either player's outcome.
        for row, payoffs in enumerate(game.values):
            expected = sum(payoff * probability for payoff, probability in zip(payoffs, full_opponent))
            if expected > player_value + 1e-6:
                return None
        for column in range(len(game.column_labels)):
            expected = sum(game.values[row][column] * full_player[row] for row in range(len(game.row_labels)))
            if expected < player_value - 1e-6:
                return None
        return NashSolution(
            row_strategy=self._normalise(tuple(full_player)),
            column_strategy=self._normalise(tuple(full_opponent)),
            value=player_value,
            solver="support-enumeration",
        )

    @staticmethod
    def _normalise(values: tuple[float, ...]) -> tuple[float, ...]:
        clipped = tuple(max(0.0, value) for value in values)
        total = sum(clipped)
        if total <= _TOLERANCE:
            raise ValueError("strategy has no probability mass")
        return tuple(value / total for value in clipped)


def _solve_linear_system(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting for a small square system."""
    dimension = len(vector)
    augmented = [row[:] + [target] for row, target in zip(matrix, vector)]
    for pivot_column in range(dimension):
        pivot_row = max(range(pivot_column, dimension), key=lambda row: abs(augmented[row][pivot_column]))
        if abs(augmented[pivot_row][pivot_column]) <= _TOLERANCE:
            return None
        augmented[pivot_column], augmented[pivot_row] = augmented[pivot_row], augmented[pivot_column]
        pivot = augmented[pivot_column][pivot_column]
        augmented[pivot_column] = [value / pivot for value in augmented[pivot_column]]
        for row in range(dimension):
            if row == pivot_column:
                continue
            multiplier = augmented[row][pivot_column]
            augmented[row] = [
                current - multiplier * pivot_value
                for current, pivot_value in zip(augmented[row], augmented[pivot_column])
            ]
    return [augmented[row][-1] for row in range(dimension)]
