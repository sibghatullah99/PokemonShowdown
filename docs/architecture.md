# Architecture and Milestone 1 Contract

## Design decision

The real Showdown server is deliberately kept behind an adapter. AI algorithms
depend on small, typed Python objects instead of `poke-env` internals. This lets
us unit-test search and learning deterministically, then connect the same agents
to live local battles in Milestone 6.

```text
local Showdown + poke-env  ->  adapter  ->  BattleState  ->  Agent
                                                       ->  Decision
dashboard <---------------- telemetry / explanations <---+
```

## Milestone 1 acceptance criteria

1. Every agent receives a `BattleState` and returns a legal `Action`.
2. Random selection is seedable for reproducible experiments.
3. Max-Damage chooses the highest expected-damage legal move, with a stable
   tie-breaker.
4. A tiny deterministic simulator can apply damage actions for smoke tests.
5. The implementation has automated unit tests and no runtime dependency on a
   network service.

## Future interfaces

- `Agent.choose_action(state)` is the single engine boundary.
- `Decision` carries the selected action, optional action probabilities, and
  explainable metadata; dashboard and tournament code consume it unchanged.
- The live adapter will translate a poke-env battle into `BattleState` without
  putting poke-env imports in core AI modules.

