# ShowdownMind

ShowdownMind is a CS-272 Artificial Intelligence semester project: an AI battle
agent for a **local** Pokemon Showdown server (Generation 9 singles). The final
system will play full battles autonomously and make its reasoning visible through
a Streamlit dashboard.

## Project goals

The project implements and compares:

- Random and max-damage baseline agents.
- Chance-aware expectiminimax with alpha-beta pruning.
- A zero-sum Nash mixed-strategy player.
- Bayesian move/item beliefs and an HMM plan tracker.
- A CSP team builder and TD(lambda) self-play evaluation learner.
- Tournament, Elo, confidence-interval, and ablation tooling.

The source proposal and guide are retained in this repository for traceability.

## Milestones

| Milestone | Scope | Completion evidence |
| --- | --- | --- |
| 1. Foundation | Architecture, deterministic battle abstraction, baselines, tests | Agents select legal actions; tests pass |
| 2. Search | Damage/evaluation model and expectiminimax | Search statistics and benchmark tests |
| 3. Game theory | Payoff matrix and Nash solver | Valid mixed strategies and matrix tests |
| 4. Opponent model | Bayesian beliefs and HMM plans | Beliefs update after observations |
| 5. Learning/team | CSP teams and TD(lambda) | Legal teams and saved learned weights |
| 6. Integration/UI | poke-env adapter and Streamlit dashboard | Local live-battle demo |
| 7. Evaluation | Seeded tournaments and supported agent/search ablations | JSON/CSV results, win-rate intervals, Elo, and SVG charts |

## Quick start (Milestone 2)

Use Python 3.11 or newer. No third-party packages are required for the current
milestone.

```powershell
python -m unittest discover -s tests -v
python -m showdownmind.demo
```

For later milestones, create a virtual environment and install the needed extras:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,science,dashboard,showdown]"
```

## Honest scope

The look-ahead simulator will intentionally simplify complex abilities, items,
and move effects. It is a teaching project focused on AI techniques, not a full
replacement for Pokemon Showdown's battle engine. All battle experiments will
run against a local server, never public matchmaking.

Milestone 2 models chance as hit/miss branches and uses a simplified sequential
reply model for search. Milestone 3 adds a Nash solver for simultaneous moves;
the payoff matrix and both mixed strategies are retained with each decision for
the future dashboard heatmap.

Milestone 4 adds Bayesian hidden move/item beliefs and an HMM over the
opponent's broad plan (stall, setup, or offense). The included JSON prior is a
small offline example; substitute a versioned Smogon usage export for real
experiments.

Milestone 5 adds a CSP team builder with MRV/forward checking and a linear
TD(lambda) learner. The learner is deliberately small and explainable: it tunes
the same HP, status, and boost ideas used by the hand-built evaluator.

## Dashboard and local integration (Milestone 6)

```powershell
pip install -e ".[dashboard]"
python -m streamlit run showdownmind/dashboard/app.py
```

Run from the repository root to load the dashboard theme. In **Battle Arena**,
open **Match settings** to choose the agents, Pokémon and random seed. Use
**Next turn** to step through the match or **Finish battle** to resolve it.
The offline arena gives both agents the same three moves. Pokémon and types
are cosmetic.

**AI Insights** lets you review either agent's decisions and HP history for
each completed turn. The separate Rotom-Wash example illustrates opponent
beliefs and win probabilities. **Agent Lab** runs a single seeded tournament
match, and **Results** reads saved tournament files.

For local Showdown battles, install
`.[showdown]`, start your own Showdown server, and use
`showdownmind.integration.build_local_player(...)`. The adapter has no
public-server configuration.

## Tournament evaluation (Milestone 7)

Run a reproducible round-robin with 100 games per pairing (600 games for the
four-agent roster), then write a leaderboard and SVG charts:

```powershell
python -m showdownmind.experiments.run_tournament --battles 100 --seed 2026 --output results/tournament
```

Run the supported baseline and search-depth comparisons:

```powershell
python -m showdownmind.experiments.run_tournament --ablations --battles 100 --seed 2026 --output results/ablations
```

The runner records every game seed and outcome in `tournament.json`, writes
`leaderboard.csv`, and generates `win_rates.svg` (95% Wilson intervals) and
`elo.svg`. These tournaments use the project's deliberately simplified
synthetic 1v1 environment, not live Showdown battles. See
[`docs/milestone-7-evaluation.md`](docs/milestone-7-evaluation.md) for the
scope and interpretation of these results.

## Layout

```text
showdownmind/
  agents/       interchangeable decision engines
  core/         stable battle-state and action contracts
  models/       evaluation, damage, and opponent models
  team/         constraint-based team construction
  learning/     self-play learning
  dashboard/    Streamlit UI and commentator
  experiments/  tournament and ablation runners
tests/          unit and integration tests
docs/           architecture and milestone records
```

