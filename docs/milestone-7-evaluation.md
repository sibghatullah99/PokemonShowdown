# Milestone 7 — Reproducible Evaluation

## Run

```powershell
python -m showdownmind.experiments.run_tournament --battles 100 --seed 2026 --output results/tournament
python -m showdownmind.experiments.run_tournament --ablations --battles 100 --seed 2026 --output results/ablations
```

The default roster is Random, Max-Damage, Expectiminimax, and Nash Mixed-
Strategy. Each matchup runs at least 100 games by default, alternating which
agent occupies each side. Each game receives an independent recorded seed.
The output directory contains per-game and aggregate JSON, a CSV leaderboard,
an SVG win-rate chart with 95% Wilson intervals, and an Elo chart. Elo starts
at 1000, uses K=24, and treats draws as half a point. The win-rate interval is
the Wilson interval for wins divided by all games; draws are reported
separately.

The `--ablations` roster compares Max-Damage, depth-1 and depth-3
Expectiminimax, and Nash. This tests policy and search-depth differences with
the components that are currently exposed by the agent interfaces.

## Interpretation and limits

The tournament harness runs the project's synthetic, single-active-combatant
environment: fixed moves, hit/miss accuracy, simultaneous damage, and HP-based
victory. It does not call a Showdown server. It cannot establish the quality
of full Gen 9 play, switching, six-Pokemon teams, team construction, or the
Bayesian/HMM opponent models. Those models are not currently wired into a
competing battle policy, and the learned evaluator is not exposed as an agent
variant, so the proposal's Bayesian/HMM, hand-built/learned, and CSP-team
ablations need actual integrated policies/environments before they can be
claimed. This is an explicit limitation of the available milestone-1–6
interfaces, not evidence that those components improve match outcomes.

Seeded match generation and deterministic agents are reproducible. Search has
a wall-clock budget, so exact explored-node counts can vary with machine load;
the runner compares outcomes rather than presenting those counts as a
reproducibility guarantee. Replace this environment with local-server battle
replays before describing results as Showdown tournament performance.
