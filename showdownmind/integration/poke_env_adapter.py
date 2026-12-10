"""Optional poke-env adapter; external imports happen only for live battles."""

from typing import Any

from showdownmind.agents.base import Agent
from showdownmind.core.types import Action, BattleState, Combatant
from showdownmind.dashboard.commentator import DecisionCommentator
from showdownmind.dashboard.state import CombatantView, DashboardSnapshot, TelemetryStore


def _combatant(pokemon: Any) -> Combatant:
    maximum = int(getattr(pokemon, "max_hp", 100) or 100)
    current = getattr(pokemon, "current_hp", None)
    if current is None:
        current = round(maximum * float(getattr(pokemon, "current_hp_fraction", 1.0) or 0))
    return Combatant(
        str(getattr(pokemon, "species", None) or getattr(pokemon, "name", "Unknown")),
        max(0, min(int(current), maximum)), maximum,
        str(getattr(pokemon, "status", "")) or None, dict(getattr(pokemon, "boosts", {}) or {}),
    )


def battle_to_state(battle: Any) -> BattleState:
    """Map public poke-env battle fields to the stable AI contract."""
    actions = tuple(
        Action(
            str(getattr(move, "id", None) or getattr(move, "name", "move")).lower().replace(" ", ""),
            expected_damage=float(getattr(move, "base_power", 0) or 0),
            accuracy=(float(getattr(move, "accuracy", 1.0) or 1.0) / 100 if float(getattr(move, "accuracy", 1.0) or 1.0) > 1 else float(getattr(move, "accuracy", 1.0) or 1.0)),
            priority=int(getattr(move, "priority", 0) or 0),
        ) for move in getattr(battle, "available_moves", ())
    )
    if not actions:
        raise ValueError("the current battle has no available moves")
    return BattleState(max(1, int(getattr(battle, "turn", 1) or 1)), _combatant(battle.active_pokemon), _combatant(battle.opponent_active_pokemon), actions, str(getattr(battle, "battle_tag", "local-battle")))


def build_local_player(agent: Agent, telemetry: TelemetryStore | None = None) -> Any:
    """Build a local-default poke-env Player backed by a ShowdownMind agent."""
    try:
        from poke_env.player import Player
    except ImportError as error:
        raise RuntimeError('Install live integration: pip install -e ".[showdown]"') from error
    commentator = DecisionCommentator()

    class ShowdownMindPlayer(Player):
        def choose_move(self, battle: Any) -> Any:
            state = battle_to_state(battle)
            decision = agent.choose_action(state)
            if telemetry:
                telemetry.publish(DashboardSnapshot(
                    state.turn, CombatantView(state.active.name, state.active.hp, state.active.max_hp, state.active.status, state.active.boosts),
                    CombatantView(state.opponent.name, state.opponent.hp, state.opponent.max_hp, state.opponent.status, state.opponent.boosts),
                    battle_log=(f"Turn {state.turn}: selected {decision.action.identifier}.",), action_probabilities=decision.probabilities,
                    payoff_rows=tuple(decision.context.get("payoff_rows", ())), payoff_columns=tuple(decision.context.get("payoff_columns", ())),
                    payoff_values=tuple(tuple(row) for row in decision.context.get("payoff_values", ())), search_metrics=decision.metrics,
                    commentary=commentator.explain(decision)))
            for move in battle.available_moves:
                identifier = str(getattr(move, "id", None) or getattr(move, "name", "")).lower().replace(" ", "")
                if identifier == decision.action.identifier:
                    return self.create_order(move)
            return self.choose_default_move()

    return ShowdownMindPlayer(battle_format="gen9randombattle")
