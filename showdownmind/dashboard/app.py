"""Run with: ``python -m streamlit run showdownmind/dashboard/app.py``."""

from __future__ import annotations

import csv
import base64
import html
import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from showdownmind.dashboard.sample_data import demo_snapshot
from showdownmind.experiments.tournament import AgentSpec, ablation_roster, default_roster, run_round_robin
from showdownmind.core.types import Action, BattleState, Combatant


ROOT = Path(__file__).resolve().parents[2]
ARENA_ACTIONS = (
    Action("quick", expected_damage=16, accuracy=1.0, priority=1),
    Action("heavy", expected_damage=34, accuracy=0.75),
    Action("precise", expected_damage=25, accuracy=0.92),
)
ARENA_MOVES = {"quick": "Quick Jab", "heavy": "Power Strike", "precise": "Sure Shot"}
ARENA_SPECIES = {
    "Pikachu": ("Electric", 25),
    "Charizard": ("Fire / Flying", 6),
    "Garchomp": ("Dragon / Ground", 445),
    "Gengar": ("Ghost / Poison", 94),
    "Lucario": ("Fighting / Steel", 448),
}


def _load_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _load_battles(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not path.exists():
        return [], []
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], []
    return result.get("summaries", []), result.get("battles", [])


def _agent_specs() -> dict[str, AgentSpec]:
    return {spec.name: spec for spec in default_roster()}


@lru_cache(maxsize=10)
def _artwork_data(name: str) -> str:
    """Embed bundled transparent artwork so it renders without an image server."""
    path = ROOT / "showdownmind" / "dashboard" / "assets" / f"{name.lower()}.png"
    return base64.b64encode(path.read_bytes()).decode("ascii")


def _metric_row(st, snapshot) -> None:
    first, second, third = st.columns(3)
    with first:
        chance = snapshot.win_probabilities[-1] if snapshot.win_probabilities else 0.5
        st.metric("Estimated win chance", f"{chance:.0%}", help="Demo estimate from the sample battle.")
    with second:
        st.metric("Turn", f"{snapshot.turn:02d}")
    with third:
        hp_edge = snapshot.player.hp_percent - snapshot.opponent.hp_percent
        st.metric("HP edge", f"{hp_edge:+d} pts", help="Your HP percentage minus the opponent's.")


def _combatant(st, name: str, hp: int, maximum: int, status: str | None, boosts: Mapping[str, int], *, ours: bool) -> None:
    percent = round(100 * hp / maximum) if maximum else 0
    safe_name = html.escape(name)
    letter = html.escape(name[:1].upper())
    color = "#1da77a" if ours else "#ef883c"
    art_name = "rotom-wash" if name.lower() == "rotom-wash" else name.lower().replace(" ", "-")
    art_path = ROOT / "showdownmind" / "dashboard" / "assets" / f"{art_name}.png"
    avatar = (
        f'<img src="data:image/png;base64,{_artwork_data(art_name)}" alt="">'
        if art_path.exists() else letter
    )
    status_text = html.escape((status or "Healthy").replace("brn", "Burned").replace("par", "Paralyzed"))
    boost_text = html.escape(" · ".join(f"{key.upper()} +{value}" for key, value in boosts.items() if value) or "No boosts")
    st.markdown(
        f"""<div class="fighter">
          <div class="fighter-top"><div class="fighter-avatar" style="--fighter:{color}">{avatar}</div>
            <div><div class="fighter-label">{'YOUR POKÉMON' if ours else 'OPPONENT'}</div>
            <div class="fighter-name">{safe_name}</div><div class="fighter-status">{status_text} <span>·</span> {boost_text}</div></div>
            <div class="fighter-hp"><strong>{percent}%</strong><small>{hp} / {maximum} HP</small></div>
          </div><div class="hp-track"><div class="hp-fill {'opponent' if not ours else ''}" style="width:{percent}%"></div></div>
        </div>""",
        unsafe_allow_html=True,
    )


def _style(st) -> None:
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Orbitron:wght@600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
        .stApp { background:#070811; color:#eef1f8; font-family:'Plus Jakarta Sans',sans-serif; }
        [data-testid="stHeader"] { display:none!important; }
        [data-testid="stAppViewContainer"] .main .block-container { max-width:1420px; padding:0 2.4vw 5rem; }
        h1,h2,h3 { color:#f4f5fb; font-family:'Orbitron',sans-serif !important; letter-spacing:-.035em; }
        .stMarkdown, .stMarkdown p, label, [data-testid="stCaptionContainer"] { color:#bac1d2; }
        html { scroll-behavior:smooth;scroll-padding-top:88px; }
        .site-nav { position:fixed;top:0;left:0;right:0;z-index:2147483000;display:flex;justify-content:space-between;align-items:center;
          gap:1rem;min-height:68px;padding:.55rem clamp(.8rem,3vw,2rem);pointer-events:auto;
          background:#090a13eF; border-bottom:1px solid #ffffff14; backdrop-filter:blur(18px); }
        .site-brand { display:flex;align-items:center;gap:.65rem;white-space:nowrap;color:#fff!important;text-decoration:none!important;border:0!important;font:700 .9rem 'Orbitron',sans-serif;letter-spacing:.08em; }
        .site-links { display:flex; align-items:center; gap:clamp(.6rem,2vw,1.8rem); }
        .site-links a { display:inline-flex;align-items:center;min-height:44px;position:relative;z-index:1;color:#c6cbda!important;text-decoration:none!important;border:0!important;font-size:.83rem;font-weight:600;transition:color .2s; }
        .site-links a:hover { color:#ff73ad!important; }
        .site-links a:focus-visible,.site-brand:focus-visible,.hero-action:focus-visible { outline:2px solid #ffb7d4;outline-offset:3px;border-radius:8px; }
        .hero-action { text-decoration:none!important;border:0!important; }
        .pokeball-mark { position:relative; display:inline-block; width:25px; height:25px; border:2px solid #f6f7fb; border-radius:50%;
          background:linear-gradient(#f25262 0 47%,#25283a 47% 54%,#f6f7fb 54%); box-shadow:0 0 14px #f2526260; }
        .pokeball-mark:after { content:''; position:absolute; width:7px;height:7px;left:7px;top:7px;border:2px solid #25283a;border-radius:50%;background:#f6f7fb; }
        .cosmic-hero { position:relative; isolation:isolate; overflow:hidden; width:100vw; margin-left:calc(50% - 50vw); height:min(92svh,1000px); min-height:620px;
          background:radial-gradient(ellipse at 50% 44%,#25263f 0,#131624 38%,#090a14 75%,#070811 100%); }
        .cosmic-hero:before { content:''; position:absolute; inset:0; z-index:-1; opacity:.8;
          background-image:radial-gradient(2px 2px at 12% 19%,#fff 45%,transparent 70%),radial-gradient(1px 1px at 26% 68%,#9dd9f6 55%,transparent 75%),radial-gradient(2px 2px at 85% 28%,#fff 45%,transparent 70%),radial-gradient(1px 1px at 74% 78%,#ffd2e1 55%,transparent 75%),radial-gradient(1px 1px at 57% 13%,#fff 55%,transparent 75%),radial-gradient(2px 2px at 92% 63%,#a8dcff 50%,transparent 75%); background-size:370px 280px; }
        .cosmic-nebula { position:absolute; inset:-15%; z-index:-1; background:radial-gradient(ellipse at 17% 40%,#e4488025,transparent 33%),radial-gradient(ellipse at 81% 52%,#e0a94320,transparent 31%),radial-gradient(ellipse at 50% 100%,#287caa25,transparent 45%); filter:blur(12px); }
        .hero-planet { position:absolute; border-radius:50%; pointer-events:none; }
        .hero-planet.one { width:95px;height:95px;right:9%;top:24%;background:radial-gradient(circle at 34% 30%,#ffca83,#e77653 52%,#7e3850);box-shadow:0 0 55px #f48d6950; }
        .hero-planet.two { width:34px;height:34px;left:13%;top:28%;background:radial-gradient(circle at 35% 30%,#b6e7ed,#4c84a2);box-shadow:0 0 35px #6bc9ef40; }
        .hero-ring { position:absolute;width:150px;height:37px;right:7%;top:30%;border:1px solid #f8c69c77;border-radius:50%;transform:rotate(-22deg); }
        .hero-wordmark { position:absolute; left:50%; top:43%; width:96%; transform:translate(-50%,-50%); text-align:center;
          white-space:nowrap; font:400 clamp(4rem,13.6vw,12.6rem)/.85 'Archivo Black',sans-serif; letter-spacing:-.075em; pointer-events:none; }
        .hero-wordmark.back { z-index:1; color:transparent; background:linear-gradient(105deg,#fff1f6,#ff83b6 50%,#f2b34b); background-clip:text; -webkit-background-clip:text;
          filter:drop-shadow(0 0 34px #f6539855); mask-image:radial-gradient(ellipse 25% 90% at 50% 50%,transparent 45%,#000 100%); }
        .hero-wordmark.front { z-index:3; color:transparent; -webkit-text-stroke:1.4px #ffacd2b5; text-shadow:0 0 30px #f861a633; }
        .hero-wordmark-sub { position:absolute;z-index:4;left:50%;top:53%;transform:translateX(-50%);color:#ffd4e5;font:600 clamp(.65rem,1.15vw,.9rem) 'Orbitron',sans-serif;letter-spacing:.36em;white-space:nowrap;text-shadow:0 2px 12px #000; }
        .hero-pika-wrap { position:absolute; z-index:2; left:50%; top:44%; width:clamp(220px,35vw,430px); aspect-ratio:1; transform:translate(-50%,-50%); animation:pika-drift 12s ease-in-out infinite; }
        .hero-pika-wrap:after { content:'';position:absolute;left:22%;right:22%;bottom:10%;height:12%;background:#05060a9c;filter:blur(19px);border-radius:50%; }
        .hero-pikachu { position:relative;z-index:1;width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 24px 35px #000a) drop-shadow(0 0 28px #f8c84b55); }
        @keyframes pika-drift { 0%,100% { transform:translate(-50%,-48%) rotate(-4deg); } 27% { transform:translate(calc(-50% + 10vw),calc(-50% - 17px)) rotate(3deg); } 58% { transform:translate(calc(-50% - 12vw),calc(-50% + 7px)) rotate(-2deg); } 82% { transform:translate(calc(-50% + 16vw),calc(-50% - 9px)) rotate(4deg); } }
        .hero-copy { position:absolute;z-index:4;left:50%;bottom:13%;transform:translateX(-50%);width:min(92%,720px);text-align:center;color:#e5e8f1!important;font-size:1rem;line-height:1.7;text-shadow:0 2px 16px #000; }
        .hero-eyebrow { position:absolute;z-index:4;top:14%;left:50%;transform:translateX(-50%);color:#ffc0d9;font:600 .74rem 'Orbitron',sans-serif;letter-spacing:.2em;text-align:center;white-space:nowrap; }
        .hero-action { position:absolute;z-index:4;left:50%;bottom:5%;transform:translateX(-50%);display:inline-flex;align-items:center;gap:.55rem;
          padding:.78rem 1.25rem;border-radius:999px;background:linear-gradient(135deg,#f55291,#d92c72);color:#fff;text-decoration:none;font-weight:700;box-shadow:0 10px 32px #e6448555; }
        .hero-scroll { position:absolute;z-index:4;left:50%;bottom:1.1%;transform:translateX(-50%);color:#939bb1;font-size:.64rem;letter-spacing:.18em;text-transform:uppercase; }
        .page-section { padding:2.4rem 0 2.8rem;border-bottom:1px solid #ffffff13;scroll-margin-top:88px; }
        .section-head { margin-bottom:1.3rem; }
        .section-kicker { color:#fb79ad;font:600 .7rem 'Orbitron',sans-serif;letter-spacing:.16em;text-transform:uppercase; }
        .section-kicker:before { content:'';display:inline-block;vertical-align:-2px;width:11px;height:11px;margin-right:.55rem;border:1px solid #fff;border-radius:50%;background:linear-gradient(#f25262 0 44%,#222637 44% 56%,#fff 56%);box-shadow:0 0 10px #f2526255; }
        .site-footer { display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:.75rem;padding:2rem .5rem 0;color:#70798e;font-size:.68rem;letter-spacing:.06em; }
        .site-footer a { color:#ff83b3;text-decoration:none; }
        .site-footer .pokeball-mark { width:17px;height:17px; }.site-footer .pokeball-mark:after { width:5px;height:5px;left:4px;top:4px;border-width:1.5px; }
        .section-title { margin:.4rem 0;color:#f3f4f8;font:700 clamp(1.4rem,3vw,2.1rem) 'Orbitron',sans-serif; }
        .section-copy { color:#aeb6ca;font-size:.92rem; }
        .fighter { background:linear-gradient(145deg,#111522,#0d111d);border:1px solid #ffffff17;border-radius:18px;padding:1.1rem 1.25rem;margin:.35rem 0 .8rem; }
        .fighter-top { display:flex;align-items:center;gap:.95rem; }
        .fighter-avatar { width:54px;height:54px;flex:none;border-radius:17px;display:grid;place-items:center;background:linear-gradient(145deg,var(--fighter),#262739);color:white;font:700 1.45rem 'Orbitron'; }
        .fighter-avatar img { width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 3px 3px #0006); }
        .fighter-label { color:#9099af;font-size:.66rem;font-weight:700;letter-spacing:.13em; }
        .fighter-name { color:#f5f5f8;font:600 1.28rem 'Orbitron';margin-top:.08rem; }
        .fighter-status { color:#aeb6c8;font-size:.76rem;margin-top:.12rem; }
        .fighter-status span { color:#687287;padding:0 .2rem; }
        .fighter-hp { margin-left:auto;text-align:right;display:flex;flex-direction:column; }
        .fighter-hp strong { color:#f5f5f8;font:600 1.12rem 'Orbitron'; }.fighter-hp small { color:#9ca5b9;font-size:.72rem; }
        .hp-track { width:100%;height:9px;margin-top:1rem;border-radius:20px;overflow:hidden;background:#242a3a; }
        .hp-fill { height:100%;border-radius:20px;background:linear-gradient(90deg,#39d6a0,#d7e65a); }.hp-fill.opponent { background:linear-gradient(90deg,#ff766d,#ffc15e); }
        .decision { border-left:3px solid #fb669e;padding:.15rem 0 .15rem 1rem;margin:.75rem 0;color:#dce0e9; }.decision-label { color:#ff82b1;font-size:.68rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;margin-bottom:.3rem; }
        div[data-testid="stMetric"] { background:#111522;padding:.85rem 1rem;border:1px solid #ffffff17;border-radius:16px; }
        div[data-testid="stMetricLabel"] { color:#aab3c6; }div[data-testid="stMetricValue"] { color:#f5f5f8;font-family:'Orbitron',sans-serif; }
        div[data-testid="stExpander"] { border:1px solid #ffffff20;border-radius:14px;background:#0c101c; }
        .section-label { color:#929bb1;font-size:.7rem;font-weight:700;letter-spacing:.13em;text-transform:uppercase;margin:.5rem 0 .65rem; }
        .stButton > button[kind="primary"] { border:0;font-weight:700;background:#f34e8a;color:#fff; }
        .arena-fighter { min-height:340px;padding:1.05rem 1.15rem;border-radius:21px;background:radial-gradient(ellipse at 50% 38%,#28314a 0,transparent 66%),linear-gradient(145deg,#121725,#0d111c);border:1px solid #ffffff1b; }
        .arena-meta { display:flex;justify-content:space-between;gap:.5rem;color:#a0a9bd;font-size:.72rem; }
        .arena-sprite { height:185px;display:flex;align-items:center;justify-content:center; }
        .arena-sprite img { width:185px;height:175px;object-fit:contain;filter:drop-shadow(0 16px 16px #0009); }
        .arena-sprite-left img { transform:scaleX(-1); }.arena-sprite-left { animation:arena-lunge-left .55s ease both; }.arena-sprite-right { animation:arena-lunge-right .55s ease both; }
        @keyframes arena-lunge-left { 50% { transform:translateX(18px) scale(1.06); } }@keyframes arena-lunge-right { 50% { transform:translateX(-18px) scale(1.06); } }
        .arena-name { color:#f4f5f8;font:700 1.5rem 'Orbitron'; }.arena-hp-caption { display:flex;justify-content:space-between;color:#aab2c4;font-size:.77rem;margin-top:.8rem; }
        .arena-hp-caption b { color:#e8eaf1; }.arena-hp-track { background:#252b3a;border-radius:20px;height:11px;overflow:hidden;margin:.4rem 0 .75rem; }
        .arena-hp-fill { height:100%;border-radius:20px;background:linear-gradient(90deg,#21c995,#b7dd5b);transition:width .65s cubic-bezier(.2,.8,.2,1); }
        .arena-hp-fill.low { background:linear-gradient(90deg,#ed586a,#f4ad52); }.arena-move { min-height:1.15rem;color:#ffc277;font-size:.75rem;font-weight:700; }
        .arena-versus { text-align:center;padding-top:9rem;color:#ff80ae;font:700 1.4rem 'Orbitron';filter:drop-shadow(0 0 15px #f45f9755); }
        .arena-turn { padding:.8rem 1rem;margin:.45rem 0;border-radius:12px;color:#c3c9d6;background:#101522;border:1px solid #ffffff19; }.arena-turn b { color:#ffd16f; }
        .stSelectbox label,.stNumberInput label,.stRadio label { color:#d0d5df!important; }
        [data-baseweb="select"]>div,[data-testid="stNumberInput"] input { background:#101522;color:#eff1f6;border-color:#ffffff22; }
        [data-testid="stDataFrame"] { border:1px solid #ffffff18; }
        @media(max-width:800px) { .site-nav { top:0;flex-wrap:wrap;justify-content:center;gap:.1rem;min-height:76px;padding:.35rem .6rem; }.site-brand { width:100%;justify-content:center;font-size:.74rem; }.site-links { flex-wrap:wrap;justify-content:center;gap:0 .85rem; }.site-links a { min-height:44px;font-size:.69rem; }
          .cosmic-hero { height:78svh;min-height:570px; }.hero-wordmark { font-size:15vw; }.hero-pika-wrap { width:min(66vw,330px);top:43%; }
          .hero-copy { bottom:15%;font-size:.9rem; }.hero-eyebrow { top:11%;font-size:.62rem; }.hero-wordmark-sub { top:52%;letter-spacing:.2em; }.hero-planet.one { right:5%;width:62px;height:62px; }
          .arena-fighter { min-height:290px;padding:.8rem; }.arena-sprite { height:145px; }.arena-sprite img { width:145px;height:140px; }.arena-versus { padding-top:7rem; } }
        @media(prefers-reduced-motion:reduce) { *,*::before,*::after { animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important; } }
        </style>""",
        unsafe_allow_html=True,
    )


def _show_battle(st, snapshot) -> None:
    _metric_row(st, snapshot)
    player, vs, opponent = st.columns([5, 1, 5])
    with player:
        _combatant(st, snapshot.player.name, snapshot.player.hp, snapshot.player.max_hp,
                   snapshot.player.status, snapshot.player.boosts, ours=True)
    with vs:
        st.markdown("<div style='text-align:center;padding-top:2.8rem;color:#82918b;font-weight:700'>VS</div>", unsafe_allow_html=True)
    with opponent:
        _combatant(st, snapshot.opponent.name, snapshot.opponent.hp, snapshot.opponent.max_hp,
                   snapshot.opponent.status, snapshot.opponent.boosts, ours=False)

    decision_col, chart_col = st.columns([5, 7], gap="large")
    with decision_col:
        st.markdown('<div class="section-label">Coach’s call</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="decision"><div class="decision-label">AI reasoning</div>{html.escape(snapshot.commentary)}</div>', unsafe_allow_html=True)
        if snapshot.battle_log:
            with st.expander("Battle highlights", expanded=False):
                for item in snapshot.battle_log:
                    st.write(f"• {item}")
    with chart_col:
        st.markdown('<div class="section-label">Momentum · estimated win chance</div>', unsafe_allow_html=True)
        values = list(snapshot.win_probabilities)
        if values:
            try:
                import plotly.graph_objects as go

                figure = go.Figure(go.Scatter(
                    x=list(range(1, len(values) + 1)), y=[value * 100 for value in values],
                    mode="lines+markers", line={"color": "#1da77a", "width": 3, "shape": "spline"},
                    marker={"size": 7, "color": "#f0a044"}, fill="tozeroy", fillcolor="rgba(29,167,122,.12)",
                    hovertemplate="Turn %{x}<br>Win chance %{y:.0f}%<extra></extra>"))
                figure.update_layout(height=245, margin={"l": 8, "r": 10, "t": 10, "b": 8},
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font={"color": "#52635d"}, xaxis_title=None, yaxis_title=None,
                    yaxis={"range": [0, 100], "ticksuffix": "%", "gridcolor": "rgba(45,75,58,.12)"},
                    xaxis={"gridcolor": "rgba(45,75,58,.08)", "dtick": 1})
                st.plotly_chart(figure, use_container_width=True, config={"displayModeBar": False})
            except ImportError:
                st.line_chart({"Win chance": values})
        else:
            st.info("Win chance history appears when battle telemetry is connected.")

    with st.expander("Opponent read & decision details", expanded=False):
        left, right = st.columns(2)
        with left:
            st.markdown("**Likely opponent plan**")
            if snapshot.strategy_beliefs:
                st.bar_chart(snapshot.strategy_beliefs, horizontal=True)
            else:
                st.caption("No opponent plan observations yet.")
            st.markdown("**Possible hidden moves**")
            st.write(dict(snapshot.move_beliefs) or "No move clues yet.")
        with right:
            st.markdown("**Possible held items**")
            st.write(dict(snapshot.item_beliefs) or "No item clues yet.")
            st.markdown("**Search diagnostics**")
            st.json(dict(snapshot.search_metrics))
        if snapshot.payoff_values and snapshot.payoff_columns:
            st.markdown("**Move matchup payoff**")
            st.dataframe({column: [row[index] for row in snapshot.payoff_values]
                          for index, column in enumerate(snapshot.payoff_columns)}, hide_index=True)


def _start_arena(st, signature: tuple[object, ...], roster: Mapping[str, AgentSpec]) -> None:
    seed = int(signature[-1])
    st.session_state["arena_signature"] = signature
    st.session_state["arena_hp"] = [240, 240]
    st.session_state["arena_turn"] = 1
    st.session_state["arena_logs"] = []
    st.session_state["arena_ended"] = False
    st.session_state["arena_winner"] = None
    st.session_state["arena_last"] = None
    st.session_state["arena_rng"] = random.Random(seed)
    st.session_state["arena_agents"] = (
        roster[str(signature[2])].factory(seed ^ 0xA5A5),
        roster[str(signature[3])].factory(seed ^ 0x5A5A),
    )


def _advance_arena(st, signature: tuple[object, ...], roster: Mapping[str, AgentSpec]) -> None:
    if st.session_state.get("arena_signature") != signature:
        _start_arena(st, signature, roster)
    if st.session_state["arena_ended"]:
        return

    _, species_a, agent_a_name, agent_b_name, species_b, seed = signature
    hp_a, hp_b = st.session_state["arena_hp"]
    turn = st.session_state["arena_turn"]
    actions = ARENA_ACTIONS
    state_a = BattleState(turn, Combatant(str(species_a), hp_a, 240), Combatant(str(species_b), hp_b, 240), actions, f"arena-{seed}-a")
    state_b = BattleState(turn, Combatant(str(species_b), hp_b, 240), Combatant(str(species_a), hp_a, 240), actions, f"arena-{seed}-b")
    agent_a, agent_b = st.session_state["arena_agents"]
    action_a = agent_a.choose_action(state_a).action
    action_b = agent_b.choose_action(state_b).action
    agent_a.observe_opponent_action(action_b)
    agent_b.observe_opponent_action(action_a)
    rng = st.session_state["arena_rng"]
    damage_a = round(action_a.expected_damage) if rng.random() <= action_a.accuracy else 0
    damage_b = round(action_b.expected_damage) if rng.random() <= action_b.accuracy else 0
    hp_a, hp_b = max(0, hp_a - damage_b), max(0, hp_b - damage_a)
    st.session_state["arena_hp"] = [hp_a, hp_b]
    log = {
        "turn": turn,
        "a": f"{species_a}: {ARENA_MOVES[action_a.identifier]} ({damage_a} damage)",
        "b": f"{species_b}: {ARENA_MOVES[action_b.identifier]} ({damage_b} damage)",
        "hp": (hp_a, hp_b),
    }
    st.session_state["arena_last"] = log
    st.session_state["arena_logs"] = [*st.session_state["arena_logs"], log]
    if hp_a == 0 or hp_b == 0:
        st.session_state["arena_ended"] = True
        st.session_state["arena_winner"] = (
            str(species_a) if hp_a > 0 and hp_b == 0 else
            str(species_b) if hp_b > 0 and hp_a == 0 else "Draw"
        )
    elif turn >= 50:
        st.session_state["arena_ended"] = True
        st.session_state["arena_winner"] = str(species_a) if hp_a > hp_b else str(species_b) if hp_b > hp_a else "Draw"
    else:
        st.session_state["arena_turn"] = turn + 1


def _arena_fighter(st, name: str, agent_name: str, hp: int, *, left: bool, move: str = "") -> None:
    type_name, _ = ARENA_SPECIES[name]
    percent = round(100 * hp / 240)
    alignment = "left" if left else "right"
    sprite = "arena-sprite-left" if left else "arena-sprite-right"
    move_label = html.escape(move or "Waiting for first move")
    st.markdown(
        f"""<div class="arena-fighter" style="text-align:{alignment}">
          <div class="arena-meta"><span>{html.escape(agent_name)}</span><span>{type_name}</span></div>
          <div class="arena-sprite {sprite}"><img src="data:image/png;base64,{_artwork_data(name)}" alt="Official artwork of {html.escape(name)}"></div>
          <div class="arena-name">{html.escape(name)}</div>
          <div class="arena-hp-caption"><b>{percent}% HP</b><span>{hp} / 240</span></div>
          <div class="arena-hp-track"><div class="arena-hp-fill {'low' if percent < 30 else ''}" style="width:{percent}%"></div></div>
          <div class="arena-move">{move_label}</div>
        </div>""",
        unsafe_allow_html=True,
    )


def _show_arena(st) -> None:
    st.subheader("Battle arena")
    st.caption("Pick two engines and watch their Pokémon battle one turn at a time.")
    roster = _agent_specs()
    agents = list(roster)
    names = list(ARENA_SPECIES)
    picks = st.columns([2, 2, 2, 2, 1])
    with picks[0]:
        species_a = st.selectbox("Your Pokémon", names, index=0, key="arena_species_a")
    with picks[1]:
        agent_a = st.selectbox("Your AI", agents, index=2, key="arena_agent_a")
    with picks[2]:
        species_b = st.selectbox("Rival Pokémon", names, index=2, key="arena_species_b")
    with picks[3]:
        agent_b = st.selectbox("Rival AI", agents, index=1, key="arena_agent_b")
    with picks[4]:
        seed = st.number_input("Seed", min_value=0, max_value=999999, value=42, step=1, key="arena_seed")

    signature = ("arena-v1", species_a, agent_a, agent_b, species_b, int(seed))
    if st.session_state.get("arena_signature") != signature:
        _start_arena(st, signature, roster)
    last = st.session_state.get("arena_last") or {}
    hp_a, hp_b = st.session_state["arena_hp"]
    arena_left, versus, arena_right = st.columns([5, 1, 5], gap="small")
    with arena_left:
        _arena_fighter(st, species_a, agent_a, hp_a, left=True, move=last.get("a", ""))
    with versus:
        effect = "💥" if last else "VS"
        st.markdown(f'<div class="arena-versus">{effect}</div>', unsafe_allow_html=True)
    with arena_right:
        _arena_fighter(st, species_b, agent_b, hp_b, left=False, move=last.get("b", ""))

    controls, status_col = st.columns([2, 5])
    with controls:
        next_col, auto_col, reset_col = st.columns(3)
        with next_col:
            next_turn = st.button("Next turn", type="primary", disabled=st.session_state["arena_ended"], key="arena_next")
        with auto_col:
            auto = st.button("Auto play", disabled=st.session_state["arena_ended"], key="arena_auto")
        with reset_col:
            reset = st.button("Reset", key="arena_reset")
        if reset:
            _start_arena(st, signature, roster)
            st.rerun()
        if next_turn:
            _advance_arena(st, signature, roster)
            st.rerun()
        if auto:
            while not st.session_state["arena_ended"]:
                _advance_arena(st, signature, roster)
            st.rerun()
    with status_col:
        turn = st.session_state["arena_turn"]
        if st.session_state["arena_ended"]:
            winner = st.session_state["arena_winner"]
            (st.success if winner != "Draw" else st.info)(f"{winner} wins!" if winner != "Draw" else "The battle is a draw.")
        else:
            st.markdown(f"<div class='arena-turn'>TURN <b>{turn:02d}</b> <span>·</span> Choose <b>Next turn</b> or let the duel play out.</div>", unsafe_allow_html=True)

    with st.expander("Battle log", expanded=False):
        logs = st.session_state["arena_logs"]
        if not logs:
            st.caption("The battle log will appear after the first turn.")
        else:
            for item in reversed(logs):
                a_hp, b_hp = item["hp"]
                st.write(f"Turn {item['turn']} · {item['a']} · {item['b']} · HP {a_hp}–{b_hp}")
    st.caption("Class-project battle sandbox: three simplified attacks, hit/miss rolls, simultaneous damage, and one HP bar per side. It is not the full Pokémon Showdown battle engine.")


def _show_ai_lab(st) -> None:
    st.subheader("AI sparring lab")
    st.caption("Pit two decision engines against each other in a quick, seeded sandbox match.")
    roster = _agent_specs()
    choices = list(roster)
    left, right, seed_col = st.columns([2, 2, 1])
    with left:
        first = st.selectbox("Corner one", choices, index=2, key="lab_first")
    with right:
        second = st.selectbox("Corner two", choices, index=1, key="lab_second")
    with seed_col:
        seed = st.number_input("Seed", min_value=0, max_value=999999, value=42, step=1)
    if first == second:
        st.warning("Choose two different agents to start a matchup.")
        return
    if st.button("Run sparring match", type="primary", use_container_width=True):
        st.session_state["sparring_result"] = run_round_robin(
            (roster[first], roster[second]), battles_per_pair=1, seed=int(seed), max_turns=100
        )
    result = st.session_state.get("sparring_result")
    if result:
        game = result.battles[0]
        if game.winner:
            st.success(f"{game.winner} wins in {game.turns} turns.")
        else:
            st.info(f"The match ended in a draw after {game.turns} turns.")
        a, b, c = st.columns(3)
        with a:
            st.metric("First pick", game.first_agent)
        with b:
            st.metric("Winner", game.winner or "Draw")
        with c:
            st.metric("Turns", game.turns)
        st.caption(f"Match seed: {game.seed}. Change the seed and rerun to see how chance affects the outcome.")
        st.info("Sandbox rules: three fixed attacks, accuracy rolls, simultaneous damage, and one HP bar per side.")


def _show_results(st) -> None:
    tournament_path = ROOT / "results" / "tournament" / "tournament.json"
    ablation_path = ROOT / "results" / "ablations" / "tournament.json"
    summaries, battles = _load_battles(tournament_path)
    if not summaries:
        summaries = _load_csv(ROOT / "results" / "tournament" / "leaderboard.csv")
    if not summaries:
        st.info("No saved tournament yet. Run the tournament command to fill this view.")
        return

    st.subheader("Engine leaderboard")
    metric = st.radio("Rank by", ["Elo", "Win rate"], horizontal=True, label_visibility="collapsed")
    key = "elo" if metric == "Elo" else "win_rate"
    rows = sorted(summaries, key=lambda row: float(row.get(key, 0)), reverse=True)
    try:
        import plotly.graph_objects as go

        values = [float(row["elo"]) for row in rows] if key == "elo" else [100 * float(row["win_rate"]) for row in rows]
        errors = None
        if key == "win_rate" and all("ci_low" in row and "ci_high" in row for row in rows):
            errors = {"type": "data", "symmetric": False,
                      "array": [100 * (float(row["ci_high"]) - float(row["win_rate"])) for row in rows],
                      "arrayminus": [100 * (float(row["win_rate"]) - float(row["ci_low"])) for row in rows]}
        chart = go.Figure(go.Bar(x=values, y=[str(row["agent"]) for row in rows], orientation="h",
            marker_color="#26a77b", error_x=errors,
            hovertemplate="%{y}<br>" + ("Elo %{x:.0f}" if key == "elo" else "Win rate %{x:.1f}%") + "<extra></extra>"))
        chart.update_layout(height=300, margin={"l": 8, "r": 20, "t": 8, "b": 8},
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#52635d"}, xaxis={"gridcolor": "rgba(45,75,58,.12)"},
            yaxis={"autorange": "reversed"})
        st.plotly_chart(chart, use_container_width=True, config={"displayModeBar": False})
    except ImportError:
        st.dataframe(rows, hide_index=True, use_container_width=True)

    summaries_ablation, _ = _load_battles(ablation_path)
    if summaries_ablation:
        with st.expander("Search-depth ablation", expanded=False):
            st.dataframe(summaries_ablation, hide_index=True, use_container_width=True)

    if battles:
        names = sorted({game["first_agent"] for game in battles} | {game["second_agent"] for game in battles})
        selected = st.selectbox("Inspect head-to-head", names, key="result_agent")
        rivals = sorted({game["second_agent"] if game["first_agent"] == selected else game["first_agent"]
                         for game in battles if selected in (game["first_agent"], game["second_agent"])})
        rival = st.selectbox("Against", rivals, key="result_rival") if rivals else None
        if rival:
            games = [game for game in battles if {game["first_agent"], game["second_agent"]} == {selected, rival}]
            wins = sum(game["winner"] == selected for game in games)
            draws = sum(game["winner"] is None for game in games)
            st.caption(f"{selected}: {wins} wins · {len(games) - wins - draws} losses · {draws} draws across {len(games)} games")
            with st.expander("Show individual matches", expanded=False):
                st.dataframe(games, hide_index=True, use_container_width=True)
    st.caption("These rankings come from the simplified offline battle model, not live Pokémon Showdown matches.")


def main() -> None:
    try:
        import streamlit as st
    except ImportError as error:
        raise SystemExit('Install the dashboard extra: pip install -e ".[dashboard]"') from error

    st.set_page_config(page_title="ShowdownMind | Pokémon Battle Lab", page_icon="⚡", layout="wide")
    _style(st)
    snapshot = demo_snapshot()
    hero_html = f"""<nav class="site-nav" aria-label="Main navigation">
          <a class="site-brand" href="#home"><span class="pokeball-mark"></span><span>SHOWDOWNMIND</span></a>
          <div class="site-links"><a href="#home">Home</a><a href="#battle">Battle Arena</a>
            <a href="#coach">AI Insights</a><a href="#lab">Agent Lab</a><a href="#results">Results</a></div>
        </nav>
        <section class="cosmic-hero" id="home" aria-label="ShowdownMind cosmic hero">
          <div class="cosmic-nebula"></div><div class="hero-planet one"></div><div class="hero-ring"></div><div class="hero-planet two"></div>
          <div class="hero-wordmark back">SHOWDOWN</div>
          <div class="hero-pika-wrap"><img class="hero-pikachu" src="data:image/png;base64,{_artwork_data('pikachu')}" alt="Pikachu drifting across the ShowdownMind hero"></div>
          <div class="hero-wordmark front">SHOWDOWN</div>
          <div class="hero-wordmark-sub">POKÉMON BATTLE INTELLIGENCE</div>
          <div class="hero-eyebrow">A LITTLE STRATEGY. A LOT OF SPARK.</div>
          <p class="hero-copy">Step into the battle lab. Watch Pikachu drift through the stars, then see competing AI minds choose their next move.</p>
          <a class="hero-action" href="#battle"><span class="pokeball-mark"></span> Explore the battle arena</a>
          <div class="hero-scroll">Scroll to explore</div>
        </section>"""
    st.markdown(hero_html, unsafe_allow_html=True)

    st.markdown('<div id="battle" class="page-section"><div class="section-head"><div class="section-kicker">CHOOSE YOUR DUEL</div><h2 class="section-title">Battle Arena</h2><p class="section-copy">Pick your Pokémon and AI rivals. Advance turn by turn or let the battle play out.</p></div></div>', unsafe_allow_html=True)
    _show_arena(st)

    st.markdown('<div id="coach" class="page-section"><div class="section-head"><div class="section-kicker">READ THE BATTLE</div><h2 class="section-title">AI Insights</h2><p class="section-copy">See the recommendation, shifting win chance, and the reasoning behind a decision.</p></div></div>', unsafe_allow_html=True)
    _show_battle(st, snapshot)

    st.markdown('<div id="lab" class="page-section"><div class="section-head"><div class="section-kicker">PIT THE ENGINES</div><h2 class="section-title">Agent Lab</h2><p class="section-copy">Run a seeded match between two decision engines.</p></div></div>', unsafe_allow_html=True)
    _show_ai_lab(st)

    st.markdown('<div id="results" class="page-section"><div class="section-head"><div class="section-kicker">THE SCOREBOARD</div><h2 class="section-title">Tournament Results</h2><p class="section-copy">Explore win rates, Elo, and head-to-head records from saved tournaments.</p></div></div>', unsafe_allow_html=True)
    _show_results(st)
    st.markdown('<div class="site-footer"><span class="pokeball-mark"></span><span>SHOWDOWNMIND · BUILT FOR THE LOVE OF THE GAME</span><span>Pokémon artwork: <a href="https://github.com/PokeAPI/sprites" target="_blank" rel="noreferrer">PokeAPI sprites</a></span></div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
