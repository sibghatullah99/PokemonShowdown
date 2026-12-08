# Milestone 2 — Search and Evaluation

## Delivered

- `DamageCalculator`: an explainable approximation using level, power, attack,
  defense, STAB, type effectiveness, critical-hit multiplier, damage range, and
  accuracy. It is explicitly not an exact reproduction of Showdown's engine.
- `PositionEvaluator`: a hand-built score based on HP fraction, status, and
  stat boosts. A knockout receives a terminal score of `+/-1000`.
- `ExpectiminimaxAgent`: iterative deepening under a per-turn deadline with
  MAX, MIN, and hit/miss chance nodes. Alpha-beta pruning reduces work at MAX
  and MIN nodes without incorrectly discarding chance outcomes.
- Search telemetry: depth reached, explored nodes, pruned nodes, chance nodes,
  elapsed time, and resulting position value are attached to every `Decision`.

## Current model and deliberate limitation

Pokemon turns are simultaneous. This first search model approximates a turn as
our move, followed by the opponent's worst reply, followed by future plies.
That conservative model is useful for demonstrating expectiminimax and
alpha-beta. It is not presented as the final solution to simultaneous choice:
Milestone 3 will build a payoff matrix for both players' actions and solve it
as a zero-sum Nash mixed strategy.

## Running the evidence

```powershell
python -m unittest discover -s tests -v
python -m showdownmind.demo
```

The tests cover damage properties, terminal/feature evaluation, selecting a
better action, supplied opponent replies, and returning a legal fallback when a
time budget expires.
