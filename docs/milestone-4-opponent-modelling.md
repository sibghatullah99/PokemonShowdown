# Milestone 4 — Opponent Modelling

## Bayesian hidden information

`BayesianBelief` implements the update

`P(hypothesis | evidence) proportional to P(evidence | hypothesis) * P(hypothesis)`.

`BayesianOpponentModel` keeps independent move and item distributions. A move
or item explicitly revealed by Showdown becomes certain evidence; soft evidence
(for example, a damage range) is supplied as a likelihood table and produces a
normalised posterior instead.

`UsagePriorStore` reads portable JSON priors. The repository's
`data/example_usage_priors.json` is intentionally illustrative offline data,
not a claim about live usage statistics. Before final experiments, it must be
replaced by a dated, cited Smogon usage-data conversion.

## HMM battle plan tracker

`StrategyHMM` uses forward filtering over three hidden strategies: `stall`,
`setup`, and `offense`. Observable events include recovery, status, boosting,
attacking, and switching. Its documented initial, transition, and emission
probabilities are teaching parameters; Milestone 7 can calibrate them against
recorded local battles.

## Integration boundary

`OpponentTracker` combines both models and returns an `OpponentSnapshot` ready
for the future Streamlit belief bars. The poke-env adapter will only need to
translate Showdown events into a revealed move/item or a `BattleObservation`.
