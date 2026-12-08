"""Time-limited expectiminimax for the project's simplified battle model.

At every ply it explores MAX (our move), MIN (opponent reply), and chance
(hit/miss) nodes. Alpha-beta pruning is applied at MAX/MIN nodes; chance nodes
remain fully evaluated so expectations are mathematically sound.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from time import perf_counter
from typing import Callable

from showdownmind.agents.base import Agent
from showdownmind.core.types import Action, BattleState, Combatant, Decision
from showdownmind.models.evaluation import PositionEvaluator


class SearchTimeout(Exception):
    """Internal signal used to return the last fully searched depth."""


@dataclass(frozen=True, slots=True)
class SearchState:
    player: Combatant
    opponent: Combatant
    player_actions: tuple[Action, ...]
    opponent_actions: tuple[Action, ...]

    @property
    def terminal(self) -> bool:
        return self.player.hp == 0 or self.opponent.hp == 0


@dataclass(slots=True)
class SearchStatistics:
    depth_reached: int = 0
    nodes_explored: int = 0
    nodes_pruned: int = 0
    chance_nodes: int = 0
    elapsed_ms: float = 0.0


OpponentActionProvider = Callable[[BattleState], tuple[Action, ...]]


class ExpectiminimaxAgent(Agent):
    """Searches a simplified sequential approximation of a simultaneous turn.

    In Milestone 3, the sequential MIN reply will be complemented by a Nash
    solver for genuinely simultaneous moves. Until then, this gives us a
    conservative, measurable look-ahead baseline.
    """

    name = "Expectiminimax"

    def __init__(
        self,
        *,
        max_depth: int = 3,
        time_limit_ms: float = 150.0,
        evaluator: PositionEvaluator | None = None,
        opponent_action_provider: OpponentActionProvider | None = None,
    ) -> None:
        if max_depth < 1 or time_limit_ms <= 0:
            raise ValueError("max_depth and time_limit_ms must be positive")
        self.max_depth = max_depth
        self.time_limit_ms = time_limit_ms
        self.evaluator = evaluator or PositionEvaluator()
        self.opponent_action_provider = opponent_action_provider or (lambda state: state.legal_actions)

    def choose_action(self, state: BattleState) -> Decision:
        opponent_actions = self.opponent_action_provider(state)
        if not opponent_actions:
            raise ValueError("opponent action provider must return at least one action")
        root = SearchState(state.active, state.opponent, state.legal_actions, opponent_actions)
        deadline = perf_counter() + self.time_limit_ms / 1_000
        stats = SearchStatistics()
        best_action = state.legal_actions[0]
        best_value = float("-inf")

        for depth in range(1, self.max_depth + 1):
            try:
                action, value = self._root_search(root, depth, deadline, stats)
            except SearchTimeout:
                break
            best_action, best_value = action, value
            stats.depth_reached = depth

        stats.elapsed_ms = (perf_counter() - (deadline - self.time_limit_ms / 1_000)) * 1_000
        return Decision(
            action=best_action,
            rationale=(
                f"Search chose {best_action.identifier} at depth {stats.depth_reached}; "
                f"estimated position value {best_value:.1f}."
            ),
            metrics={
                "depth_reached": stats.depth_reached,
                "nodes_explored": stats.nodes_explored,
                "nodes_pruned": stats.nodes_pruned,
                "chance_nodes": stats.chance_nodes,
                "elapsed_ms": round(stats.elapsed_ms, 3),
                "position_value": round(best_value, 3),
            },
        )

    def _root_search(
        self, state: SearchState, depth: int, deadline: float, stats: SearchStatistics
    ) -> tuple[Action, float]:
        alpha, beta = float("-inf"), float("inf")
        best_action, best_value = state.player_actions[0], float("-inf")
        for action in state.player_actions:
            value = self._chance_after_action(state, action, True, depth, alpha, beta, deadline, stats)
            if value > best_value:
                best_action, best_value = action, value
            alpha = max(alpha, best_value)
        return best_action, best_value

    def _value(
        self, state: SearchState, depth: int, alpha: float, beta: float, deadline: float, stats: SearchStatistics
    ) -> float:
        self._check_deadline(deadline)
        stats.nodes_explored += 1
        if depth == 0 or state.terminal:
            return self.evaluator.evaluate(state.player, state.opponent)

        value = float("-inf")
        for action in state.player_actions:
            value = max(value, self._chance_after_action(state, action, True, depth, alpha, beta, deadline, stats))
            alpha = max(alpha, value)
            if alpha >= beta:
                stats.nodes_pruned += 1
                break
        return value

    def _min_reply(
        self, state: SearchState, depth: int, alpha: float, beta: float, deadline: float, stats: SearchStatistics
    ) -> float:
        value = float("inf")
        for action in state.opponent_actions:
            value = min(value, self._chance_after_action(state, action, False, depth, alpha, beta, deadline, stats))
            beta = min(beta, value)
            if alpha >= beta:
                stats.nodes_pruned += 1
                break
        return value

    def _chance_after_action(
        self, state: SearchState, action: Action, player_attacks: bool, depth: int,
        alpha: float, beta: float, deadline: float, stats: SearchStatistics,
    ) -> float:
        self._check_deadline(deadline)
        stats.chance_nodes += 1
        outcomes = self._action_outcomes(state, action, player_attacks)
        expectation = 0.0
        for probability, next_state in outcomes:
            if player_attacks:
                child_value = self.evaluator.evaluate(next_state.player, next_state.opponent) if next_state.terminal else self._min_reply(next_state, depth, alpha, beta, deadline, stats)
            else:
                child_value = self._value(next_state, depth - 1, alpha, beta, deadline, stats)
            expectation += probability * child_value
        return expectation

    @staticmethod
    def _action_outcomes(state: SearchState, action: Action, player_attacks: bool) -> tuple[tuple[float, SearchState], ...]:
        target = state.opponent if player_attacks else state.player
        hit_target = replace(target, hp=max(0, round(target.hp - action.expected_damage)))
        hit_state = replace(state, opponent=hit_target) if player_attacks else replace(state, player=hit_target)
        if action.accuracy == 1:
            return ((1.0, hit_state),)
        return ((action.accuracy, hit_state), (1 - action.accuracy, state))

    @staticmethod
    def _check_deadline(deadline: float) -> None:
        if perf_counter() >= deadline:
            raise SearchTimeout

