"""Reliable demo telemetry, used when no local battle is connected."""

from showdownmind.dashboard.state import CombatantView, DashboardSnapshot


def demo_snapshot() -> DashboardSnapshot:
    return DashboardSnapshot(
        turn=6,
        player=CombatantView("Rotom-Wash", 121, 157, "brn", {"spa": 1}),
        opponent=CombatantView("Garchomp", 88, 183, None, {"atk": 2}),
        battle_log=("Turn 5: Garchomp used Swords Dance.", "Turn 6: ShowdownMind is calculating."),
        win_probabilities=(0.48, 0.52, 0.57, 0.54, 0.61, 0.66),
        move_beliefs={"earthquake": 1.0, "dragonclaw": 0.25, "swordsdance": 1.0},
        item_beliefs={"leftovers": 0.45, "choicescarf": 0.30, "lifeorb": 0.25},
        strategy_beliefs={"stall": 0.04, "setup": 0.79, "offense": 0.17},
        payoff_rows=("hydropump", "voltswitch", "willowisp"), payoff_columns=("earthquake", "dragonclaw", "switch"),
        payoff_values=((38, 22, 14), (25, 8, 10), (12, 20, 16)), action_probabilities={"hydropump": 0.67, "voltswitch": 0.33},
        search_metrics={"depth_reached": 3, "nodes_explored": 84, "nodes_pruned": 18, "elapsed_ms": 112.4},
        commentary="Hydro Pump is preferred because it has the strongest safe payoff against the likely setup line.",
        leaderboard=({"engine": "Nash + beliefs", "elo": 1124, "win_rate": 0.64}, {"engine": "Max-Damage", "elo": 1000, "win_rate": 0.50}),
    )
