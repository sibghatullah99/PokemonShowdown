"""CLI entry point: ``python -m showdownmind.experiments.run_tournament``."""

from __future__ import annotations

import argparse

from showdownmind.experiments.tournament import ablation_roster, default_roster, run_round_robin


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a reproducible ShowdownMind offline tournament.")
    parser.add_argument("--battles", type=int, default=100, help="matches per agent pair (default: 100)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output", default="results/tournament")
    parser.add_argument("--ablations", action="store_true", help="compare baseline and search-depth variants")
    args = parser.parse_args()
    roster = ablation_roster() if args.ablations else default_roster()
    result = run_round_robin(roster, battles_per_pair=args.battles, seed=args.seed)
    result.save(args.output)
    print(f"Saved {len(result.battles)} battles to {args.output}")
    print("Agent                     W    L    D   Win rate    95% CI          Elo")
    for row in result.summaries:
        print(f"{row.agent:25} {row.wins:4} {row.losses:4} {row.draws:4}   {row.win_rate:6.1%}   "
              f"[{row.ci_low:.1%}, {row.ci_high:.1%}]  {row.elo:7.1f}")


if __name__ == "__main__":
    main()
