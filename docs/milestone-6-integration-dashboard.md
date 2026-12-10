# Milestone 6 — Local Integration, Dashboard, and Commentator

## Dashboard

```powershell
pip install -e ".[dashboard]"
streamlit run showdownmind/dashboard/app.py
```

The dashboard provides the proposal's battle panel, win-probability graph,
belief bars, payoff table, mixed strategy, search statistics, commentator box,
and leaderboard. It uses deterministic demo telemetry until a live battle is
connected, making the interface safe to demonstrate without a server.

## Local Showdown adapter

Install the live extra, start a local Pokemon Showdown server, then construct a
player using `build_local_player(agent)`. The adapter translates public
poke-env battle fields into `BattleState`, asks a project agent to choose an
action, then returns the matching poke-env order. It deliberately relies on
poke-env's localhost default configuration and contains no public-server setup.

The current poke-env docs identify `Player.choose_move(battle)` as the intended
extension point and localhost as the default server configuration. Exact server
startup still needs validation on the final presentation machine.
