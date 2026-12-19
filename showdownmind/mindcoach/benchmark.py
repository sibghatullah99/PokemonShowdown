"""Run a small reproducible comparison against all five original policies."""

import json
from statistics import median

from showdownmind.dashboard.arena import ACTIONS, Arena, Matchup
from showdownmind.experiments.tournament import default_roster
from showdownmind.mindcoach.prompts import HERE
from showdownmind.mindcoach.runtime import NAME


def run():
    games, times = [], []
    for spec in default_roster():
        wins = losses = draws = 0
        for i in range(4):
            order = (NAME, spec.name) if i % 2 == 0 else (spec.name, NAME)
            arena = Arena(Matchup(engines=order, seed=2026 + i))
            arena.finish()
            for turn in arena.turns:
                decision = turn.decisions[i % 2]
                assert decision.action in ACTIONS
                times.append(decision.metrics["model_ms"])
            hp, other = arena.hp[i % 2], arena.hp[1 - i % 2]
            wins += hp > other
            losses += hp < other
            draws += hp == other
        games.append({"Rival": spec.name, "Wins": wins, "Losses": losses, "Draws": draws})
        print(games[-1], flush=True)
    data = {
        "games": games,
        "legal": len(times),
        "median_ms": median(times[1:]),
        "first_ms": times[0],
    }
    print(data, flush=True)
    (HERE / "benchmark.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
