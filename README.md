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

Use Python 3.11 or newer. The core simulator works with the standard library.
Install the dev or dashboard extras to include the NumPy-based Vesper tests.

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

Run from the repository root to load the dashboard theme. Drag the opening
mascot to park it, then double-click to resume roaming. The arrow keys and
Enter do the same. The title accepts an optional transparent
`showdownmind/dashboard/assets/pikachu-hd.png`. The arena also accepts
`<species>-hd.png` overrides. Preserve the transparent square canvas and
pose alignment so the rig's joints still match. The animation uses the
supplied fighter images with original timing, camera moves and effects.
The [mountain arena](showdownmind/dashboard/assets/summit.png) has a
[generation note](showdownmind/dashboard/assets/summit.md).

In **Battle Arena**, select **You vs Vesper**, **You vs AI** or **AI vs AI**.
**Match settings** changes agents, Pokémon and the random seed.
**Start fight** plays continuously. **Pause** stops after the current exchange.
**Next turn** plays one exchange. In player modes both automatic controls
choose the most accurate available knockout or follow a preset attack sequence.
Select an attack yourself to play manually. In spectator mode the selected
agents decide every turn and **Finish battle** skips to the last exchange.
**Replay** repeats the animation without consuming another roll. The speed
button cycles through 1×, 1.5× and 2×. Sound starts muted. The arena respects
the browser's reduced-motion setting.

Attacks resolve simultaneously even though the animations play in sequence.
The opponent gets the pre-turn state and can observe your previous choices.
Each side has 240 HP and the same three attacks. Pokémon and types are cosmetic.

**AI Insights** lets you review either agent's decisions and HP history for
each completed turn. The separate Rotom-Wash example illustrates opponent
beliefs and win probabilities. **Agent Lab** runs a single seeded tournament
match, and **Results** reads saved tournament files.

For local Showdown battles, install
`.[showdown]`, start your own Showdown server, and use
`showdownmind.integration.build_local_player(...)`. The adapter has no
public-server configuration.

## Vesper 01

Vesper is a small, domain-specific language model trained from random weights for
ShowdownMind. Select **You vs Vesper**, then choose a move or press **Start fight**.
The **Vesper** tab offers next-move advice, counterfactuals, a team solver, a
base-stat browser and training results. Try "What should I play next?",
"What if I used Sure Shot on turn 2?" or "What is Mewtwo's speed?".

The dashboard includes a 1.56 MB NumPy checkpoint in
`showdownmind/mindcoach/vesper.npz`. It runs on CPU without a second process,
external model downloads, API keys or internet access. Keep the matching
`vesper.json` report alongside it. If the weights are missing or mismatched,
the other agents and reference tools remain available.

### Architecture and scope

Vesper uses 420,608 parameters in a decoder-only transformer with three
pre-normalized blocks, four causal attention heads, width 128, SiLU feed-forward
layers and a 24-token context. Word and position embeddings are trained jointly
with a linear numerical input projection. The training objective predicts answer
tokens autoregressively, giving extra weight to the first decision.

Battle inputs contain current HP, the rival's previous move and reachability
flags for one or two hits. The model scores the three allowed move tokens.
The agent masks illegal choices and uses the largest remaining score. The
simulator owns accuracy rolls, HP and the winner. Short explanations and
post-turn reactions are decoded one token at a time and checked against the
facts before display. Their vocabulary and phrasing come from a small supervised
corpus. Other questions use keyword routing and direct retrieval from the
match log, rules, solver and species data. Vesper is intended for these
specific tasks and has no general-purpose chat training.

### Data and evaluation

The training snapshot includes [1,025 default species](showdownmind/mindcoach/species.csv)
from the [PokéAPI repository](https://github.com/PokeAPI/pokeapi/tree/master/data/v2/csv).
[Source URLs and download hashes](showdownmind/mindcoach/sources.json) identify
the two original tables. The CSV stores the default forms' names, species IDs
and six base stats in stat ID order. Thirteen individual API records provide
additional details such as types and abilities in the reference browser.

The reproducible corpus includes 2,880 simulated decision prompts, 14,899
three-value comparisons and 10 recap examples. The battle teacher favors an
immediate knockout, then knockouts in two repeated attacks, then expected damage.
Holdout positions use rival HP divisible by four. Holdout species include
every tenth species ID and the original four test species. The trainer also
drops exact test prompts from the training split. Stat ties use the first
maximum. Recap phrases are training examples only.

| Evaluation | Earlier Qwen adapter | Vesper 01 |
| --- | ---: | ---: |
| Original held-out move choices | 28 / 30 | 30 / 30 |
| Original held-out stat comparisons | 5 / 12 | 12 / 12 |
| Seeded match wins / losses / draws | 6 / 8 / 6 | 6 / 8 / 6 |
| Median warm decision on the development laptop | 694 ms | 2.644 ms |

Vesper also matched the teacher on 960/960 expanded held-out positions and
selected the highest supplied stat on 1,887/1,887 expanded held-out comparisons.
These narrow tasks use engineered inputs and repeated patterns. The scores
measure agreement with known rules. Broader language ability and strategic
strength require separate evaluation. The reference comparison keeps the same examples with model-specific
input formats. The small benchmark plays each of five agents four times on
seeds 2026 through 2029, alternating seats. All 192 Vesper moves were legal.
The standard tournament roster and saved results remain unchanged.

### Reproduce the model

Training is optional. To retrain, use Python 3.13 from the repository root.
Stop the dashboard before replacing the bundled checkpoint. The scripts use
the checked-in data, a fixed seed of 2026 and 1,400 optimizer steps.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[train,dashboard,science]"
.\.venv\Scripts\python.exe -m showdownmind.mindcoach.train
.\.venv\Scripts\python.exe -m showdownmind.mindcoach.benchmark
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Every 100 steps the trainer saves model, optimizer and RNG state under
`artifacts/vesper/resume.pt`. Run the training command with `--resume` to
continue an interrupted run with the same corpus. The app uses the separate
portable NPZ export. The benchmark writes `showdownmind/mindcoach/benchmark.json`.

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

