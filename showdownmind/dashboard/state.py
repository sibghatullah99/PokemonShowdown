"""Dependency-free telemetry schema shared by a battle player and dashboard."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from threading import RLock


@dataclass(frozen=True, slots=True)
class CombatantView:
    name: str
    hp: int
    max_hp: int
    status: str | None = None
    boosts: Mapping[str, int] = field(default_factory=dict)

    @property
    def hp_percent(self) -> int:
        return round(100 * self.hp / self.max_hp) if self.max_hp else 0


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    turn: int
    player: CombatantView
    opponent: CombatantView
    battle_log: tuple[str, ...] = ()
    win_probabilities: tuple[float, ...] = ()
    move_beliefs: Mapping[str, float] = field(default_factory=dict)
    item_beliefs: Mapping[str, float] = field(default_factory=dict)
    strategy_beliefs: Mapping[str, float] = field(default_factory=dict)
    payoff_rows: tuple[str, ...] = ()
    payoff_columns: tuple[str, ...] = ()
    payoff_values: tuple[tuple[float, ...], ...] = ()
    action_probabilities: Mapping[str, float] = field(default_factory=dict)
    search_metrics: Mapping[str, float | int] = field(default_factory=dict)
    commentary: str = "Waiting for a decision."
    leaderboard: tuple[Mapping[str, float | int | str], ...] = ()

    def to_dict(self) -> dict[str, object]:
        def view(value: CombatantView) -> dict[str, object]:
            return {"name": value.name, "hp": value.hp, "max_hp": value.max_hp, "status": value.status, "boosts": dict(value.boosts)}
        return {
            "turn": self.turn, "player": view(self.player), "opponent": view(self.opponent),
            "battle_log": list(self.battle_log), "win_probabilities": list(self.win_probabilities),
            "move_beliefs": dict(self.move_beliefs), "item_beliefs": dict(self.item_beliefs), "strategy_beliefs": dict(self.strategy_beliefs),
            "payoff_rows": list(self.payoff_rows), "payoff_columns": list(self.payoff_columns), "payoff_values": [list(row) for row in self.payoff_values],
            "action_probabilities": dict(self.action_probabilities), "search_metrics": dict(self.search_metrics), "commentary": self.commentary,
            "leaderboard": [dict(row) for row in self.leaderboard],
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> "DashboardSnapshot":
        def view(value: object) -> CombatantView:
            row = dict(value)  # type: ignore[arg-type]
            return CombatantView(str(row["name"]), int(row["hp"]), int(row["max_hp"]), row.get("status"), row.get("boosts", {}))
        return cls(
            turn=int(raw["turn"]), player=view(raw["player"]), opponent=view(raw["opponent"]),
            battle_log=tuple(raw.get("battle_log", ())), win_probabilities=tuple(float(x) for x in raw.get("win_probabilities", ())),
            move_beliefs=dict(raw.get("move_beliefs", {})), item_beliefs=dict(raw.get("item_beliefs", {})), strategy_beliefs=dict(raw.get("strategy_beliefs", {})),
            payoff_rows=tuple(raw.get("payoff_rows", ())), payoff_columns=tuple(raw.get("payoff_columns", ())),
            payoff_values=tuple(tuple(float(x) for x in row) for row in raw.get("payoff_values", ())),
            action_probabilities=dict(raw.get("action_probabilities", {})), search_metrics=dict(raw.get("search_metrics", {})),
            commentary=str(raw.get("commentary", "")), leaderboard=tuple(dict(row) for row in raw.get("leaderboard", ())),
        )


class TelemetryStore:
    """Thread-safe in-process handoff for the local battle player."""
    def __init__(self, initial: DashboardSnapshot) -> None:
        self._snapshot, self._lock = initial, RLock()

    def publish(self, snapshot: DashboardSnapshot) -> None:
        with self._lock:
            self._snapshot = snapshot

    def read(self) -> DashboardSnapshot:
        with self._lock:
            return self._snapshot
