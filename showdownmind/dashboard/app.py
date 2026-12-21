"""Run with ``python -m streamlit run showdownmind/dashboard/app.py``."""

from __future__ import annotations

import base64
import csv
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from showdownmind.dashboard.arena import ACTIONS, HUMAN, MAX_HP, MOVES, ROSTER, Arena, Matchup
from showdownmind.dashboard.coach import show_coach
from showdownmind.dashboard.sample_data import demo_snapshot
from showdownmind.experiments.tournament import run_round_robin
from showdownmind.mindcoach.runtime import NAME, ModelError, installed, model

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results"
GOLD = "#ffd43b"
SILVER = "#e8e5df"
SPECIES = {
    "Pikachu": ("Electric",),
    "Charizard": ("Fire", "Flying"),
    "Garchomp": ("Dragon", "Ground"),
    "Gengar": ("Ghost", "Poison"),
    "Lucario": ("Fighting", "Steel"),
}
STRATEGIES = {
    HUMAN: "Pick an attack below the arena. The rival cannot see your current move.",
    NAME: "Vesper scores the three legal attacks using HP and the last enemy move.",
    "Random": "Picks a legal move at random.",
    "Max-Damage": "Picks the highest damage after accounting for accuracy.",
    "Expectiminimax": "Looks ahead at rival replies, hits and misses.",
    "Nash Mixed-Strategy": "Solves the payoff matrix and samples an equilibrium move.",
    "Opponent-Adaptive": "Learns the rival’s habits and adjusts how much risk to take.",
}
LABELS = {
    **MOVES,
    "hydropump": "Hydro Pump",
    "willowisp": "Will-O-Wisp",
    "voltswitch": "Volt Switch",
    "earthquake": "Earthquake",
    "dragonclaw": "Dragon Claw",
    "swordsdance": "Swords Dance",
    "choicescarf": "Choice Scarf",
    "lifeorb": "Life Orb",
}


@lru_cache(maxsize=8)
def _asset(name: str) -> str:
    return base64.b64encode((HERE / "assets" / name).read_bytes()).decode("ascii")


def _header() -> None:
    css = (HERE / "style.css").read_text(encoding="utf-8")
    css = css.replace("SUMMIT_PNG", _asset("summit.png"))
    css = css.replace("ORBITRON_TTF", _asset("Orbitron.ttf"))
    st.html(f"<style>{css}</style>")
    st.html("""
    <div class="masthead">
      <div class="brand">
        <i aria-hidden="true"></i>
        <span>Showdown<b>Mind</b></span>
      </div>
      <div class="mode"><i></i>Local arena</div>
    </div>""")


def _title(title: str, subtitle: str) -> None:
    st.html(f'<div class="title"><h1>{title}</h1>{subtitle}</div>')


def _available_agents() -> list[str]:
    return [name for name in ROSTER if name != NAME or installed()]


@st.dialog("Match settings")
def _settings(matchup: Matchup) -> None:
    st.caption("Applying these settings starts a fresh battle.")
    choices = _available_agents()
    with st.form("match_setup", border=False):
        species, engines = [], []
        for side, col in enumerate(st.columns(2)):
            with col:
                st.markdown(f"**Player {side + 1}**")
                species.append(
                    st.selectbox(
                        f"Pokémon {side + 1}",
                        list(SPECIES),
                        list(SPECIES).index(matchup.species[side]),
                    )
                )
                if side == 0 and matchup.engines[0] == HUMAN:
                    engines.append(HUMAN)
                    st.caption("You control this fighter.")
                    continue
                engines.append(
                    st.selectbox(
                        f"AI agent {side + 1}",
                        choices,
                        choices.index(matchup.engines[side]),
                    )
                )
        seed = st.number_input(
            "Random seed",
            0,
            999999,
            matchup.seed,
            1,
            help="Use the same seed to repeat the random rolls.",
        )
        if st.form_submit_button("Start battle", type="primary", width="stretch"):
            _reset(Matchup(tuple(species), tuple(engines), seed))
            st.rerun()


def _reset(matchup: Matchup) -> None:
    st.session_state.arena = Arena(matchup)
    for key in ("review_turn", "coach_history", "battle_error", "what_if"):
        st.session_state.pop(key, None)


def _play(match, number, move=None, finish=False) -> None:
    arena = st.session_state.arena
    if arena.id != match or len(arena.turns) != number or arena.ended:
        return
    st.session_state.pop("battle_error", None)
    try:
        if finish:
            arena.finish()
        else:
            arena.advance(move, assist=move is None)
    except ModelError as exc:
        st.session_state.battle_error = str(exc)
    if arena.turns:
        st.session_state.review_turn = len(arena.turns)
        st.session_state.what_if = len(arena.turns)


def _fighter(arena: Arena, side: int) -> str:
    name = arena.matchup.species[side]
    source = name.lower()
    if (HERE / "assets" / (source + "-hd.png")).is_file():
        source += "-hd"
    engine = arena.matchup.engines[side]
    hp = arena.hp[side]
    pct = 100 * hp / MAX_HP
    types = "".join(f'<span class="type {kind}">{kind}</span>' for kind in SPECIES[name])
    return f"""
      <div class="side p{side + 1}">
        <div class="policy"><b>P{side + 1}</b>{escape(engine)}</div>
        <div class="name"><strong>{name}</strong>{types}</div>
        <div class="health"><div style="width:{pct}%"></div></div>
        <div class="numbers"><span>{hp} <small>/ {MAX_HP} HP</small></span>{pct:.0f}%</div>
      </div>
      <img class="sprite p{side + 1} {"fainted" if not hp else ""}"
           src="data:image/png;base64,{_asset(source + ".png")}" alt="{name}">"""


def _result(arena: Arena) -> str:
    if not arena.ended:
        return "In progress" if arena.turns else "Ready to battle"
    if arena.hp[0] == arena.hp[1]:
        return "Draw"
    side = arena.hp.index(max(arena.hp))
    return f"P{side + 1} · {arena.matchup.species[side]} wins!"


def _decisions(arena: Arena, turn=None) -> str:
    rows = []
    for side, engine in enumerate(arena.matchup.engines):
        detail = STRATEGIES[engine]
        if turn:
            # Use the same move names as the buttons.
            detail = re.sub(
                r"\b(quick|heavy|precise)\b", lambda m: MOVES[m[0]], turn.decisions[side].rationale
            )
        rows.append(
            f'<div class="reason p{side + 1}"><b>P{side + 1} · {escape(engine)}</b>'
            f"<div>{escape(detail)}</div></div>"
        )
    return "".join(rows)


def _log(arena: Arena) -> str:
    if not arena.turns:
        if arena.human:
            return '<div class="entry"><b>Match ready</b><div>Pick your opening move below the fighters.</div></div>'
        return f"""<div class="entry"><b>Match ready</b>
          <div>Both players start with {MAX_HP} HP. Select <strong>Next turn</strong>
          to reveal their first moves.</div></div>"""
    entries = []
    for turn in reversed(arena.turns):
        lines = []
        for side, decision in enumerate(turn.decisions):
            damage = turn.damage[side]
            outcome = f"{damage} damage" if damage else "Missed"
            lines.append(
                f'<div class="play p{side + 1}"><b>P{side + 1}</b>'
                f"{MOVES[decision.action.identifier]}<span>{outcome}</span></div>"
            )
        entries.append(
            f'<div class="entry"><b>Turn {turn.number:02}</b> · '
            f"HP {turn.hp[0]} / {turn.hp[1]}{''.join(lines)}</div>"
        )
    return "".join(entries)


def _opening_scene() -> None:
    hd = (HERE / "assets/pikachu-hd.png").is_file()
    image = _asset("pikachu-hd.png" if hd else "pikachu.png")
    script = (HERE / "hero.js").read_text(encoding="utf-8")
    script += "\n".join(
        (HERE / name).read_text(encoding="utf-8") for name in ("rig.js", "fight.js", "battle.js")
    )
    st.html(
        f"""
      <section class="opening" aria-label="ShowdownMind">
        <div class="planet" aria-hidden="true"></div>
        <div class="moon" aria-hidden="true"></div>
        <div class="eyebrow">Pokémon Battle Intelligence</div>
        <div class="wordmark">SHOWDOWN<span>MIND</span></div>
        <div class="mascot {"hd" if hd else ""}" role="button" tabindex="0"
             aria-label="Move Pikachu with arrow keys or drag. Press Enter to resume roaming.">
          <img draggable="false" src="data:image/png;base64,{image}" alt="">
        </div>
        <div class="wordmark outline" aria-hidden="true">SHOWDOWN<span>MIND</span></div>
        <a class="enter-arena" href="#battle-arena" target="_self">
          Enter Battle Arena <span aria-hidden="true">↓</span>
        </a>
      </section><script>{script}</script>""",
        unsafe_allow_javascript=True,
    )


def _modes(arena: Arena):
    modes = {
        "You vs Vesper": (HUMAN, NAME),
        "You vs AI": (HUMAN, "Opponent-Adaptive"),
        "AI vs AI": Matchup().engines,
    }
    if arena.human:
        selected = "You vs Vesper" if arena.matchup.engines[1] == NAME else "You vs AI"
    else:
        selected = "AI vs AI"

    with st.container(key="modes"):
        for col, (label, engines) in zip(st.columns(len(modes)), modes.items()):
            active = label == selected
            disabled = engines[1] == NAME and not installed()
            matchup = Matchup(arena.matchup.species, engines, arena.matchup.seed)
            col.button(
                label,
                type="primary" if active else "secondary",
                width="stretch",
                disabled=disabled,
                help="See Vesper for setup." if disabled else None,
                on_click=None if active else _reset,
                args=() if active else (matchup,),
            )


def _stage(arena: Arena):
    last = arena.turns[-1] if arena.turns else None
    before = arena.turns[-2].hp if len(arena.turns) > 1 else (MAX_HP, MAX_HP)
    frame = {
        "key": f"{arena.id}-{len(arena.turns)}",
        "match": arena.id,
        "turn": len(arena.turns),
        "error": bool(st.session_state.get("battle_error")),
        "max": MAX_HP,
        "before": before,
        "hp": arena.hp,
        "moves": [d.action.identifier for d in last.decisions] if last else [],
        "labels": [MOVES[d.action.identifier] for d in last.decisions] if last else [],
        "damage": last.damage if last else [],
        "ended": arena.ended,
    }
    turn = max(1, len(arena.turns))
    st.html(f"""
      <div class="stadium {"exchange" if last else "intro"} {"manual" if arena.human else "spectator"}"
           data-frame="{escape(json.dumps(frame))}">
        <div class="landscape"></div>
        <div class="turn">TURN <b>{turn:02}</b></div>
        {_fighter(arena, 0)}{_fighter(arena, 1)}
        <div class="winner">{_result(arena) if arena.ended else ""}</div>
        <div class="attack-title"></div>
      </div>""")


def _commentary(arena):
    if not arena.turns:
        if arena.matchup.engines == (HUMAN, NAME):
            return "Start fight plays for you against Vesper. Pick a move for manual control."
        return (
            "Start fight plays automatically. Pick a move to take control."
            if arena.human
            else "Start fight plays every exchange. Next turn plays just one."
        )
    last = arena.turns[-1]
    if arena.matchup.engines == (HUMAN, NAME):
        move = last.decisions[1].action.identifier
        reply = model.reaction(move, bool(last.damage[1]), bool(last.damage[0]))
        if arena.ended:
            reply += " Review the match in Vesper."
        elif arena.hp[0] <= 16:
            reply += " Quick Jab can finish this."
        elif arena.hp[1] <= 25:
            reply += " One Sure Shot could knock me out."
        return "Vesper \u00b7 " + reply
    line = []
    for i, d in enumerate(last.decisions):
        name = arena.matchup.species[i]
        result = f"hit for {last.damage[i]}" if last.damage[i] else "missed"
        line.append(f"{name}’s {MOVES[d.action.identifier]} {result}.")
    return " ".join(line)


def _controls(arena):
    number = len(arena.turns)
    with st.container(key="moves"):
        with st.container(key="transport"):
            play, step, tools, reset = st.columns(
                [1.35, 1.15, 2.8, 1], vertical_alignment="center", gap="small"
            )
            if arena.ended:
                play.html('<div class="final-label">Match over</div>')
            else:
                play.html('<button type="button" class="start-fight">Start fight</button>')
            step.button(
                "Next turn",
                key="advance_battle",
                width="stretch",
                disabled=arena.ended,
                on_click=_play,
                args=(arena.id, number),
            )
            tools.html("""
                <div class="stage-tools">
                  <button class="speed" type="button" aria-label="Playback speed">1x</button>
                  <button class="replay" type="button">Replay</button>
                  <button class="sound" type="button" aria-pressed="false">Sound off</button>
                </div>""")
            reset.button(
                "Rematch" if arena.ended else "Reset",
                key="reset_battle",
                on_click=_reset,
                args=(arena.matchup,),
                width="stretch",
            )
        st.html(
            f'<div class="callout" role="status"><b>{_result(arena)}</b> {_commentary(arena)}</div>'
        )
        if arena.ended:
            return
        if arena.human:
            for i, (col, move) in enumerate(zip(st.columns(3), ACTIONS)):
                col.button(
                    f"**{MOVES[move.identifier]}**  \n{int(move.expected_damage)} DMG \u00b7 {move.accuracy:.0%}",
                    key=f"attack_{i}",
                    width="stretch",
                    on_click=_play,
                    args=(arena.id, number, move),
                )
        else:
            st.button(
                "Finish battle",
                icon=":material/fast_forward:",
                width="stretch",
                on_click=_play,
                args=(arena.id, number),
                kwargs={"finish": True},
            )


def _show_arena(arena: Arena) -> None:
    _opening_scene()
    with st.container(key="arena_heading"):
        title, settings = st.columns([4, 1], vertical_alignment="center")
        with title:
            st.html("""
              <div id="battle-arena" class="title">
                <h1>Battle Arena</h1>Choose your opponent or watch two agents battle.
              </div>""")
        with settings:
            if st.button("Match settings", icon=":material/tune:", width="stretch"):
                _settings(arena.matchup)

    _modes(arena)
    if st.session_state.get("battle_error"):
        st.error(st.session_state.battle_error)
    with st.container(key="arena"):
        _stage(arena)
        _controls(arena)
    last = arena.turns[-1] if arena.turns else None
    with st.container(key="recap"):
        log, insights = st.columns(2)
        with log.container(key="log_panel"):
            st.markdown("#### :material/receipt_long: Battle log")
            st.html(f'<div class="log">{_log(arena)}</div>')
        with insights.container(key="reason_panel"):
            label = f"Decisions on turn {last.number}" if last else "Agent strategies"
            st.markdown(f"#### :material/neurology: {label}")
            st.html(_decisions(arena, last))
    with st.expander("Arena rules and moves"):
        st.write(
            "Both fighters attack simultaneously. Pokémon and types are cosmetic. "
            "A knockout ends the match. After 50 turns, the higher HP wins. Equal HP is a draw."
        )
        st.table(
            [
                {
                    "Move": MOVES[a.identifier],
                    "Damage on hit": int(a.expected_damage),
                    "Accuracy": f"{a.accuracy:.0%}",
                }
                for a in ACTIONS
            ]
        )


def _label(key: str) -> str:
    return LABELS.get(key, key.replace("_", " ").capitalize())


def _bars(title, values) -> None:
    st.markdown(f"**{title}**")
    for key, value in sorted(values.items(), key=lambda pair: -pair[1]):
        st.progress(float(value), text=f"{_label(key)} · {value:.0%}")


def _payoff(rows, columns, values) -> None:
    st.markdown("**Move payoffs**")
    st.table(
        [
            {"Your move": _label(name), **{_label(k): v for k, v in zip(columns, row)}}
            for name, row in zip(rows, values)
        ]
    )


def _history(series, limit, suffix="", highlight=None, start=0) -> None:
    chart = go.Figure()
    for i, (label, values) in enumerate(series.items()):
        chart.add_scatter(
            name=label,
            x=list(range(start, start + len(values))),
            y=values,
            mode="lines+markers",
            line_color=[GOLD, SILVER][i],
            line_dash="dash" if i else "solid",
            marker_size=6 if i else 10,
            hovertemplate="%{y:.0f}" + suffix + "<extra>%{fullData.name}</extra>",
        )
    if highlight is not None:
        chart.add_vline(x=highlight, line_dash="dot", line_color="#99999f")
    chart.update_layout(
        height=260,
        margin={"l": 8, "r": 12, "t": 12, "b": 8},
        hovermode="x unified",
        xaxis={"title": "Turn", "dtick": max(1, len(next(iter(series.values()))) // 12)},
        yaxis={"range": [0, limit * 1.07], "ticksuffix": suffix},
        legend={"orientation": "h", "y": 1.03, "yanchor": "bottom"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})


def _demo() -> None:
    snapshot = demo_snapshot()
    st.caption("Example telemetry from a separate demo battle. These estimates are illustrative.")
    a, b, c = st.columns(3)
    a.metric("Estimated win chance", f"{snapshot.win_probabilities[-1]:.0%}")
    b.metric("Turn", snapshot.turn)
    c.metric("HP edge", f"{snapshot.player.hp_percent - snapshot.opponent.hp_percent:+d} pts")
    left, right = st.columns(2)
    for col, fighter in zip([left, right], [snapshot.player, snapshot.opponent]):
        status = {"brn": "Burned", "par": "Paralyzed"}.get(
            fighter.status, fighter.status or "Healthy"
        )
        boosts = " · ".join(f"{k.upper()} {v:+}" for k, v in fighter.boosts.items())
        with col.container(border=True):
            st.markdown(f"**{fighter.name}** · {status} · {boosts}")
            st.progress(fighter.hp_percent, text=f"{fighter.hp} / {fighter.max_hp} HP")
    left, right = st.columns(2)
    with left:
        st.markdown("#### Recommendation")
        st.write(snapshot.commentary)
        _bars("Action mix", snapshot.action_probabilities)
        with st.expander("Battle highlights"):
            for event in snapshot.battle_log:
                st.write(event)
    with right:
        st.markdown("#### Estimated win chance")
        _history({"Win chance": [p * 100 for p in snapshot.win_probabilities]}, 100, "%", start=1)
    for col, (title, data) in zip(
        st.columns(3),
        [
            ("Opponent plan", snapshot.strategy_beliefs),
            ("Possible moves", snapshot.move_beliefs),
            ("Held item", snapshot.item_beliefs),
        ],
    ):
        with col.container(border=True):
            _bars(title, data)
    _payoff(snapshot.payoff_rows, snapshot.payoff_columns, snapshot.payoff_values)
    st.markdown("**Search diagnostics**")
    st.table([{_label(k): v for k, v in snapshot.search_metrics.items()}])


def _show_insights(arena: Arena) -> None:
    _title("AI Insights", "Review the decisions behind each turn or explore a worked example.")
    if not arena.turns:
        st.info("Play a turn in Battle Arena to see your agents’ decisions here.")
    else:
        index = st.selectbox(
            "Review turn",
            range(len(arena.turns), 0, -1),
            format_func=lambda n: f"Turn {n:02}",
            key="review_turn",
        )
        turn = arena.turns[index - 1]
        st.html(_decisions(arena, turn))
        st.markdown("#### HP after each turn")
        _history(
            {
                f"P{i + 1} · {name}": [MAX_HP] + [t.hp[i] for t in arena.turns]
                for i, name in enumerate(arena.matchup.species)
            },
            MAX_HP,
            highlight=index,
        )
        for i, col in enumerate(st.columns(2)):
            choice = turn.decisions[i]
            with col.container(border=True):
                st.markdown(f"#### P{i + 1} · {MOVES[choice.action.identifier]}")
                st.write(f"{turn.damage[i]} damage · {choice.action.accuracy:.0%} accuracy")
                if choice.probabilities:
                    _bars("Action weights", choice.probabilities)
                for k, v in choice.metrics.items():
                    st.write(f"{_label(k)} · {v}")
                ctx = choice.context
                if "payoff_values" in ctx:
                    _payoff(ctx["payoff_rows"], ctx["payoff_columns"], ctx["payoff_values"])
    with st.expander("Sample analysis · Rotom-Wash vs Garchomp", expanded=not arena.turns):
        _demo()


def _show_ai_lab() -> None:
    _title("Agent Lab", "Compare two agents in a seeded match using the tournament rules.")
    choices = _available_agents()
    with st.container(border=True):
        left, right, seed_col = st.columns([2, 2, 1])
        first = left.selectbox("First agent", choices, index=2)
        second = right.selectbox("Second agent", choices, index=1)
        seed = seed_col.number_input("Seed", 0, 999999, 42, 1)
        left.caption(STRATEGIES[first])
        right.caption(STRATEGIES[second])
        config = (first, second, seed)
        if first == second:
            st.warning("Choose two different agents.")
            return
        if st.button("Run match", icon=":material/play_arrow:", type="primary"):
            try:
                result = run_round_robin(
                    (ROSTER[first], ROSTER[second]), battles_per_pair=1, seed=seed, max_turns=100
                )
            except ModelError as exc:
                st.error(str(exc))
                return
            st.session_state.sparring_result = (config, result.battles[0])
        previous, game = st.session_state.get("sparring_result", (None, None))
        if previous == config:
            if game.winner:
                st.success(f"{game.winner} wins in {game.turns} turns.")
            else:
                st.info(f"Draw after {game.turns} turns.")
            st.caption(f"First agent · {game.first_agent}   /   Match seed · {game.seed}")
    st.caption(
        "Offline simulation with three shared attacks, accuracy rolls and simultaneous damage."
    )


def _load_results(folder):
    path = RESULTS / folder
    try:
        data = json.loads((path / "tournament.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    rows = data.get("summaries", [])
    if not rows and (path / "leaderboard.csv").exists():
        with (path / "leaderboard.csv").open(newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
    return rows, data.get("battles", [])


def _show_results() -> None:
    _title(
        "Tournament Results",
        "Results from saved offline simulations using the simplified battle model.",
    )
    summaries, battles = _load_results("tournament")
    if not summaries:
        st.info("Run a tournament to populate the leaderboard.")
        return
    metric = st.radio("Rank by", ["Elo", "Win rate"], horizontal=True)
    key = "elo" if metric == "Elo" else "win_rate"
    rows = sorted(summaries, key=lambda r: float(r[key]), reverse=True)
    names = [r["agent"] for r in rows]
    values = [float(r[key]) * (100 if key == "win_rate" else 1) for r in rows]
    errors = None
    if key == "win_rate" and all("ci_low" in r and "ci_high" in r for r in rows):
        errors = {
            "type": "data",
            "symmetric": False,
            "color": "#ffffff",
            "array": [100 * (float(r["ci_high"]) - float(r[key])) for r in rows],
            "arrayminus": [100 * (float(r[key]) - float(r["ci_low"])) for r in rows],
        }
        st.caption("Error bars show 95% Wilson confidence intervals.")
    chart = go.Figure(
        go.Bar(
            x=values,
            y=names,
            orientation="h",
            error_x=errors,
            marker_color=[GOLD] + ["#acadb5"] * (len(rows) - 1),
            insidetextfont={"color": "#09090f"},
            text=[f"{v:.0f}" if key == "elo" else f"{v:.1f}%" for v in values],
            textposition="inside",
            insidetextanchor="start",
            hoverinfo="y+text",
        )
    )
    chart.update_layout(
        height=275,
        margin={"l": 4, "r": 12, "t": 8, "b": 4},
        xaxis={"ticksuffix": "%" if key == "win_rate" else ""},
        yaxis={"autorange": "reversed"},
    )
    st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})
    with st.expander("Leaderboard details"):
        st.dataframe(rows, hide_index=True, width="stretch")
    ablations, _ = _load_results("ablations")
    if ablations:
        with st.expander("Search-depth ablation"):
            st.dataframe(ablations, hide_index=True, width="stretch")
    if battles:
        st.markdown("#### Head-to-head record")
        left, right = st.columns(2)
        selected = left.selectbox(
            "Agent", sorted({g[k] for g in battles for k in ("first_agent", "second_agent")})
        )
        pairs = [g for g in battles if selected in (g["first_agent"], g["second_agent"])]
        rivals = sorted({g[k] for g in pairs for k in ("first_agent", "second_agent")} - {selected})
        if not rivals:
            return
        rival = right.selectbox("Against", rivals)
        games = [g for g in pairs if rival in (g["first_agent"], g["second_agent"])]
        wins = sum(g["winner"] == selected for g in games)
        draws = sum(g["winner"] is None for g in games)
        st.write(f"{selected} across {len(games)} games")
        a, b, c = st.columns(3)
        a.metric("Wins", wins)
        b.metric("Losses", len(games) - wins - draws)
        c.metric("Draws", draws)
        with st.expander("Individual matches"):
            st.dataframe(games, hide_index=True, width="stretch")


def main() -> None:
    st.set_page_config(
        page_title="ShowdownMind | Pokémon Battle Lab", page_icon="⚡", layout="wide"
    )
    _header()
    if "arena" not in st.session_state:
        _reset(Matchup(engines=(HUMAN, NAME if installed() else "Opponent-Adaptive")))
    arena = st.session_state.arena
    battle, coach, analysis, lab, results = st.tabs(
        [
            ":material/swords: Battle Arena",
            ":material/psychology: Vesper",
            ":material/neurology: AI Insights",
            ":material/science: Agent Lab",
            ":material/leaderboard: Results",
        ]
    )
    with battle:
        _show_arena(arena)
    with coach:
        _title("Vesper", "Ask about a move, review your match or explore a team.")
        show_coach(arena)
    with analysis:
        _show_insights(arena)
    with lab:
        _show_ai_lab()
    with results:
        _show_results()
    st.caption(
        "ShowdownMind · Offline simulator   /   Pokémon artwork via [PokeAPI](https://github.com/PokeAPI/sprites)"
    )


if __name__ == "__main__":
    main()
