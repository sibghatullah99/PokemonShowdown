# Milestone 3 — Simultaneous-Move Game Theory

Pokemon choices are simultaneous: an action that is best against one opponent
move can be punished by another. For each turn, `NashAgent` creates a zero-sum
payoff table where rows are our legal actions and columns are inferred opponent
actions. Its default payoff is expected damage dealt minus expected damage
received; later milestones can inject the search/evaluation model as a richer
payoff function.

`ZeroSumNashSolver` maximises the player's guaranteed payoff using linear
programming when SciPy is installed. To keep the repository runnable without a
scientific stack, it has a verified small-game support-enumeration fallback.
The fallback is deliberately limited to small move matrices, which matches the
usual four legal Pokemon moves.

Each Nash decision includes:

- our equilibrium probabilities and sampled legal action;
- opponent equilibrium probabilities;
- game value and solver name;
- row/column labels and complete payoff values for the dashboard heatmap.

Run the proof tests with:

```powershell
python -m unittest discover -s tests -v
```
