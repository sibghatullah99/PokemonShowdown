# Milestone 5 — CSP Team Builder and TD(lambda) Learning

## Team CSP

`CSPTeamBuilder` chooses a requested number of unique candidates. It enforces
offensive coverage, a minimum number of distinct types, and a limit on shared
weaknesses. Its search uses backtracking, minimum remaining values (MRV),
least-constraining candidate ordering, and forward checking. The build exposes
node, backtrack, and prune counts for comparison in Milestone 7.

`data/example_team_catalog.json` is a small offline demonstration catalogue,
not a complete legal Gen 9 dataset. The battle adapter can replace it with a
validated local Showdown catalogue before live team generation.

Load it with `load_catalog("data/example_team_catalog.json")`, then pass the
candidates to `CSPTeamBuilder` with explicit constraints.

## TD(lambda)

The linear value function learns named features: a bias, HP advantage, status
advantage, and boost advantage. For each self-play transition it applies:

`delta = reward + gamma * V(next_state) - V(state)`

and updates weights using accumulating eligibility traces. `SelfPlayTrainer`
does not hide the environment: it receives an episode factory, so the same
learning loop works with the deterministic simulator now and live local battles
after Milestone 6.

`LinearValueFunction.save(path)` and `.load(path)` store learned weights as
human-readable JSON. Generated artifacts stay out of Git by default.
