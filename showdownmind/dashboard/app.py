"""Run with: streamlit run showdownmind/dashboard/app.py"""

import csv
from pathlib import Path
from typing import Mapping

from showdownmind.dashboard.sample_data import demo_snapshot


def _bars(st, title: str, values: dict[str, float]) -> None:
    st.subheader(title)
    st.bar_chart(values, horizontal=True) if values else st.info("No observations yet.")


def _leaderboard(path: Path, fallback: tuple[Mapping[str, object], ...]) -> list[Mapping[str, object]]:
    if not path.exists():
        return list(fallback)
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main() -> None:
    try:
        import streamlit as st
    except ImportError as error:
        raise SystemExit('Install the dashboard extra: pip install -e ".[dashboard]"') from error
    snapshot = demo_snapshot()
    st.set_page_config(page_title="ShowdownMind", page_icon="⚔️", layout="wide")
    st.title("ShowdownMind — Live AI Battle Dashboard")
    st.caption("Demo mode is active until a local battle telemetry source is connected.")
    left, middle, right = st.columns(3)
    for column, label, view in ((left, "ShowdownMind", snapshot.player), (right, "Opponent", snapshot.opponent)):
        with column:
            st.subheader(f"{label}: {view.name}")
            st.progress(view.hp_percent, text=f"HP: {view.hp}/{view.max_hp} ({view.hp_percent}%)")
            st.write(f"Status: {view.status or 'healthy'}")
            st.write(f"Boosts: {dict(view.boosts) or 'none'}")
    with middle:
        st.metric("Turn", snapshot.turn)
        st.metric("Win probability", f"{snapshot.win_probabilities[-1]:.0%}")
        st.info(snapshot.commentary)
    battle, mind, theory, results = st.tabs(["Battle", "Mind Reader", "Game Theory", "Results"])
    with battle:
        st.line_chart({"win_probability": snapshot.win_probabilities})
        for line in snapshot.battle_log:
            st.code(line, language=None)
    with mind:
        first, second, third = st.columns(3)
        with first: _bars(st, "Hidden moves", dict(snapshot.move_beliefs))
        with second: _bars(st, "Hidden item", dict(snapshot.item_beliefs))
        with third: _bars(st, "Strategy belief", dict(snapshot.strategy_beliefs))
    with theory:
        st.subheader("Payoff matrix (our actions × opponent actions)")
        st.dataframe({column: [row[index] for row in snapshot.payoff_values] for index, column in enumerate(snapshot.payoff_columns)}, hide_index=True)
        _bars(st, "Our Nash mixed strategy", dict(snapshot.action_probabilities))
        st.json(dict(snapshot.search_metrics))
    with results:
        st.subheader("Tournament leaderboard")
        st.dataframe(_leaderboard(Path("results/tournament/leaderboard.csv"), snapshot.leaderboard), hide_index=True)
        ablation_path = Path("results/ablations/leaderboard.csv")
        if ablation_path.exists():
            st.subheader("Ablation results")
            st.dataframe(_leaderboard(ablation_path, ()), hide_index=True)
        st.caption("SVG charts and per-battle records are in the corresponding results folders.")


if __name__ == "__main__":
    main()
