"""Seeded, dependency-free tournaments for comparing ShowdownMind agents.

These matches use a deliberately small synthetic 1v1 damage environment. They
are useful for reproducible policy comparisons, but are not Showdown server
battles and do not evaluate teams, switching, or the full battle rules.
"""

from __future__ import annotations

import csv
import json
import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

from showdownmind.agents import (
    Agent, ExpectiminimaxAgent, MaxDamageAgent, NashAgent, OpponentAdaptiveAgent, RandomAgent,
)
from showdownmind.core.types import Action, BattleState, Combatant


AgentFactory = Callable[[int], Agent]


@dataclass(frozen=True, slots=True)
class AgentSpec:
    name: str
    factory: AgentFactory


@dataclass(frozen=True, slots=True)
class BattleResult:
    battle: int
    seed: int
    first_agent: str
    second_agent: str
    winner: str | None
    turns: int


@dataclass(frozen=True, slots=True)
class AgentSummary:
    agent: str
    wins: int
    losses: int
    draws: int
    games: int
    win_rate: float
    ci_low: float
    ci_high: float
    elo: float


@dataclass(frozen=True, slots=True)
class TournamentResult:
    seed: int
    battles_per_pair: int
    battles: tuple[BattleResult, ...]
    summaries: tuple[AgentSummary, ...]

    def save(self, output_dir: str | Path) -> None:
        """Write machine-readable results and two portable SVG charts."""
        target = Path(output_dir)
        target.mkdir(parents=True, exist_ok=True)
        (target / "tournament.json").write_text(
            json.dumps({"seed": self.seed, "battles_per_pair": self.battles_per_pair,
                        "summaries": [asdict(item) for item in self.summaries],
                        "battles": [asdict(item) for item in self.battles]}, indent=2),
            encoding="utf-8",
        )
        with (target / "leaderboard.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(asdict(self.summaries[0]).keys()))
            writer.writeheader()
            writer.writerows(asdict(item) for item in self.summaries)
        _write_charts(self.summaries, target)


def wilson_interval(wins: int, games: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score interval for a binomial win rate."""
    if games < 0 or wins < 0 or wins > games:
        raise ValueError("wins and games must satisfy 0 <= wins <= games")
    if games == 0:
        return 0.0, 0.0
    rate = wins / games
    denominator = 1 + z * z / games
    centre = (rate + z * z / (2 * games)) / denominator
    margin = z * math.sqrt(rate * (1 - rate) / games + z * z / (4 * games * games)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def run_round_robin(
    agents: Iterable[AgentSpec], *, battles_per_pair: int = 100, seed: int = 2026,
    max_turns: int = 100,
) -> TournamentResult:
    """Run paired seat-swapped matches and calculate Wilson intervals and Elo."""
    roster = tuple(agents)
    if len(roster) < 2 or len({item.name for item in roster}) != len(roster):
        raise ValueError("provide at least two agents with unique names")
    if battles_per_pair < 1 or max_turns < 1:
        raise ValueError("battles_per_pair and max_turns must be positive")
    rng = random.Random(seed)
    battles: list[BattleResult] = []
    number = 0
    for left_index, left in enumerate(roster):
        for right in roster[left_index + 1:]:
            # Each pair gets both seat orders; odd sample counts alternate deterministically.
            for game in range(battles_per_pair):
                first, second = (left, right) if game % 2 == 0 else (right, left)
                match_seed = rng.randrange(0, 2**63)
                battles.append(_play(number, match_seed, first, second, max_turns))
                number += 1
    return TournamentResult(seed, battles_per_pair, tuple(battles), _summarise(roster, battles))


def default_roster() -> tuple[AgentSpec, ...]:
    """The implemented engines, with fixed seedable constructors."""
    return (
        AgentSpec("Random", lambda seed: RandomAgent(seed)),
        AgentSpec("Max-Damage", lambda _seed: MaxDamageAgent()),
        AgentSpec("Expectiminimax", lambda _seed: ExpectiminimaxAgent(max_depth=2, time_limit_ms=100)),
        AgentSpec("Nash Mixed-Strategy", lambda seed: NashAgent(seed=seed)),
        AgentSpec("Opponent-Adaptive", lambda _seed: OpponentAdaptiveAgent()),
    )


def ablation_roster() -> tuple[AgentSpec, ...]:
    """Compare baseline and search-depth variants supported by current agents."""
    return (
        AgentSpec("Max-Damage", lambda _seed: MaxDamageAgent()),
        AgentSpec("Expectiminimax depth 1", lambda _seed: ExpectiminimaxAgent(max_depth=1)),
        AgentSpec("Expectiminimax depth 3", lambda _seed: ExpectiminimaxAgent(max_depth=3)),
        AgentSpec("Nash Mixed-Strategy", lambda seed: NashAgent(seed=seed)),
    )


def _play(number: int, seed: int, first: AgentSpec, second: AgentSpec, max_turns: int) -> BattleResult:
    rng = random.Random(seed)
    agent_a, agent_b = first.factory(seed ^ 0xA5A5), second.factory(seed ^ 0x5A5A)
    actions = (
        Action("quick", expected_damage=16, accuracy=1.0, priority=1),
        Action("heavy", expected_damage=34, accuracy=0.75),
        Action("precise", expected_damage=25, accuracy=0.92),
    )
    hp_a = hp_b = 240
    for turn in range(1, max_turns + 1):
        state_a = BattleState(turn, Combatant(first.name, hp_a, 240), Combatant(second.name, hp_b, 240), actions, f"{seed}-a")
        state_b = BattleState(turn, Combatant(second.name, hp_b, 240), Combatant(first.name, hp_a, 240), actions, f"{seed}-b")
        choice_a = agent_a.choose_action(state_a).action
        choice_b = agent_b.choose_action(state_b).action
        agent_a.observe_opponent_action(choice_b)
        agent_b.observe_opponent_action(choice_a)
        if choice_a not in actions or choice_b not in actions:
            raise ValueError("agent selected an action outside the legal action set")
        damage_a = round(choice_a.expected_damage) if rng.random() <= choice_a.accuracy else 0
        damage_b = round(choice_b.expected_damage) if rng.random() <= choice_b.accuracy else 0
        hp_a, hp_b = max(0, hp_a - damage_b), max(0, hp_b - damage_a)
        if hp_a == 0 or hp_b == 0:
            winner = first.name if hp_b == 0 and hp_a > 0 else second.name if hp_a == 0 and hp_b > 0 else None
            return BattleResult(number, seed, first.name, second.name, winner, turn)
    winner = first.name if hp_a > hp_b else second.name if hp_b > hp_a else None
    return BattleResult(number, seed, first.name, second.name, winner, max_turns)


def _summarise(roster: tuple[AgentSpec, ...], battles: list[BattleResult]) -> tuple[AgentSummary, ...]:
    scores = {spec.name: {"wins": 0, "losses": 0, "draws": 0, "games": 0} for spec in roster}
    ratings = {spec.name: 1000.0 for spec in roster}
    for game in battles:
        first, second = game.first_agent, game.second_agent
        left, right = scores[first], scores[second]
        left["games"] += 1; right["games"] += 1
        if game.winner is None:
            left["draws"] += 1; right["draws"] += 1
            actual = 0.5
        elif game.winner == first:
            left["wins"] += 1; right["losses"] += 1
            actual = 1.0
        else:
            right["wins"] += 1; left["losses"] += 1
            actual = 0.0
        expected = 1 / (1 + 10 ** ((ratings[second] - ratings[first]) / 400))
        change = 24 * (actual - expected)
        ratings[first] += change
        ratings[second] -= change
    summaries = []
    for spec in roster:
        row = scores[spec.name]
        rate = row["wins"] / row["games"] if row["games"] else 0.0
        low, high = wilson_interval(row["wins"], row["games"])
        summaries.append(AgentSummary(spec.name, row["wins"], row["losses"], row["draws"],
                                      row["games"], rate, low, high, ratings[spec.name]))
    return tuple(sorted(summaries, key=lambda item: (-item.elo, item.agent)))


def _write_charts(rows: tuple[AgentSummary, ...], directory: Path) -> None:
    """Create self-contained SVGs so chart generation needs no plotting package."""
    labels = [row.agent for row in rows]
    width, row_height, left, plot_width = 760, 44, 210, 490
    height = 70 + row_height * len(rows)
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<style>text{font:14px sans-serif;fill:#222}.title{font-size:20px;font-weight:bold}.bar{fill:#3b82f6}.ci{stroke:#111;stroke-width:2}</style>',
              '<rect width="100%" height="100%" fill="white"/>']
    for filename, title, value_fn, domain in (
        ("win_rates.svg", "Tournament score (95% Wilson interval)", lambda row: (row.win_rate, row.ci_low, row.ci_high), (0, 1)),
        ("elo.svg", "Elo ratings", lambda row: (row.elo, row.elo, row.elo), (min(r.elo for r in rows) - 50, max(r.elo for r in rows) + 50)),
    ):
        chart = [pieces[0], pieces[1], pieces[2], f'<text x="20" y="34" class="title">{title}</text>']
        lo, hi = domain
        for index, row in enumerate(rows):
            value, low, high = value_fn(row)
            y = 62 + index * row_height
            x = left + (value - lo) / (hi - lo) * plot_width
            chart.extend((f'<text x="{left-12}" y="{y+18}" text-anchor="end">{_xml(labels[index])}</text>',
                          f'<rect class="bar" x="{left}" y="{y}" width="{max(1,x-left):.1f}" height="22"/>'))
            if filename == "win_rates.svg":
                x1, x2 = left + low * plot_width, left + high * plot_width
                chart.append(f'<line class="ci" x1="{x1:.1f}" y1="{y+11}" x2="{x2:.1f}" y2="{y+11}"/>')
            chart.append(f'<text x="{min(x+7,width-55):.1f}" y="{y+17}">{value:.2f}</text>')
        chart.append("</svg>")
        (directory / filename).write_text("\n".join(chart), encoding="utf-8")


def _xml(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
