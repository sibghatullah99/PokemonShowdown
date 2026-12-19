"""Vesper tab. Keep verified facts visible separately from generated text."""

import json
from collections import Counter

import streamlit as st

from showdownmind.dashboard.arena import MOVES
from showdownmind.mindcoach.analysis import (
    CATALOG,
    alternatives,
    dex_entry,
    rank_stats,
    retrieve,
    suggest,
    summary,
    team,
)
from showdownmind.mindcoach.prompts import DEX, HERE
from showdownmind.mindcoach.runtime import ModelError, installed


def _reply(arena, question, lineup):
    source, facts = retrieve(arena, question, lineup)
    generated = ""
    if source == "Stat comparison":
        name = facts
        strongest = max(CATALOG[name], key=CATALOG[name].get)
        facts = (
            f"{name.title()}'s highest base stat is {strongest} at {CATALOG[name][strongest]}. "
            + dex_entry(name)
        )
    if installed():
        try:
            if source == "Next move":
                generated = suggest(arena)
            elif source == "Stat comparison":
                generated = rank_stats(name, ("attack", "defense", "speed"))
        except ModelError as exc:
            st.warning(str(exc))
    history = st.session_state.setdefault("coach_history", [])
    history.append((len(arena.turns), question, source, facts, generated))
    del history[:-6]


def _chat(arena, lineup):
    st.markdown("#### Ask Vesper")
    prompts = {
        "My next move": "What should I play next?",
        "Last turn": "What if I used a different move last turn?",
        "Scout P2": "Scout P2’s habits.",
    }
    with st.container(key="suggestions"):
        for col, (label, query) in zip(st.columns(3), prompts.items()):
            blocked = arena.ended if label == "My next move" else not arena.turns
            if col.button(label, disabled=blocked, width="stretch"):
                _reply(arena, query, lineup)
    with st.form("coach_question", clear_on_submit=True, border=False):
        question = st.text_input(
            "Ask about this battle, a team or a Pokémon",
            placeholder="What if I used Sure Shot on turn 2?",
            max_chars=300,
        )
        submit = st.form_submit_button("Ask coach", type="primary", width="stretch")
    if submit and question.strip():
        _reply(arena, question.strip(), lineup)
    for turn, question, source, facts, generated in reversed(
        st.session_state.get("coach_history", [])
    ):
        with st.container(border=True):
            st.text(question)
            st.caption(f"{source} · Turn {turn}")
            if generated:
                st.caption("Vesper’s pick" if source == "Next move" else "Three-stat prediction")
                st.write(generated)
            if generated and generated != facts:
                with st.expander(
                    "Match facts and teaching strategy"
                    if source == "Next move"
                    else "Full evidence",
                    expanded=True,
                ):
                    st.write(facts)
            elif not generated:
                st.write(facts)


def _review(arena):
    st.markdown("#### Match report" if arena.ended else "#### Live scouting")
    st.write(summary(arena))
    if not arena.turns:
        st.caption("Play a turn to unlock opponent habits and alternate outcomes.")
        return
    st.caption("P2 move frequency")
    counts = Counter(t.decisions[1].action.identifier for t in arena.turns)
    for key, label in MOVES.items():
        st.progress(counts[key] / len(arena.turns), text=f"{label} · {counts[key]}")
    st.markdown("#### What if?")
    number = st.selectbox(
        "Replay P1's decision",
        range(len(arena.turns), 0, -1),
        format_func=lambda n: f"Turn {n:02}",
        key="what_if",
    )
    turn = arena.turns[number - 1]
    st.caption(f"Same accuracy roll of {turn.rolls[0]:.3f} · P1 ends at {turn.hp[0]} HP")
    hp_move = MOVES[turn.decisions[0].action.identifier]
    st.table(
        [
            {
                "P1 attack": name + (" ✓" if hp_move == name else ""),
                "P2 HP": hp,
                "Extra damage": f"{turn.hp[1] - hp:+d}",
            }
            for name, hp in alternatives(arena, number).items()
        ]
    )


def _team():
    lineup = ()
    with st.expander("Build a six-member team"):
        st.caption(
            "The project’s constraint solver searches the example catalog. Teams are separate from 1v1 matches."
        )
        coverage = st.multiselect(
            "Required offensive coverage",
            [
                "water",
                "dragon",
                "fire",
                "steel",
                "ice",
                "ground",
                "fairy",
                "flying",
                "grass",
                "rock",
            ],
            default=["water", "dragon", "fire"],
        )
        limit = st.slider("Maximum teammates sharing a weakness", 1, 6, 2)
        try:
            lineup = team(coverage, limit)
        except ValueError:
            st.info("No team fits. Increase the weakness limit or remove a coverage type.")
        except FileNotFoundError:
            st.info("Install the example team catalog to use this tool.")
        for member in lineup:
            st.write(f"**{member.name}** · {' / '.join(sorted(member.types))}")
            st.caption("Covers " + ", ".join(sorted(member.offensive_coverage)))
    return lineup


def _dex():
    with st.expander("Explore the Pokédex"):
        name = st.selectbox(
            "Species", list(CATALOG), index=list(CATALOG).index("pikachu"), format_func=str.title
        )
        entry = CATALOG[name]
        st.write(dex_entry(name))
        st.caption(
            "Base stats are for reference. The arena gives every fighter the same moves and HP."
        )
        for key, value in entry.items():
            st.progress(value / 255, text=f"{key.title()} · {value}")
        if name in DEX:
            st.markdown(f"[Source on PokéAPI]({DEX[name]['source']})")
        else:
            st.markdown(
                "[Source on PokéAPI](https://github.com/PokeAPI/pokeapi/blob/master/data/v2/csv/pokemon_stats.csv)"
            )
        if installed() and st.button("Test Vesper on these stats"):
            try:
                st.write(rank_stats(name, ("attack", "defense", "speed")))
            except ModelError as exc:
                st.error(str(exc))


def _training():
    with st.expander("Model, training and evaluation"):
        st.write(
            "Vesper is a small causal transformer trained from random weights. "
            "It predicts the next token from the battle state or three numerical stats. "
            "It also generates short move explanations and match reactions. "
            "The app checks the text against the rules and reads other facts directly from the log, team solver and Pokédex."
        )
        report = HERE / "vesper.json"
        if report.exists():
            info = json.loads(report.read_text(encoding="utf-8"))
            st.caption(
                f"{info['parameters']:,} trainable parameters · {info['layers']} layers · "
                f"{info['heads']} heads · {info['steps']:,} training steps"
            )
            rows = []
            for key, title in (("battle", "Moves"), ("dex", "Stats")):
                held = info["held_out"][key]
                ref = info["reference"][key]
                rows.append(
                    {
                        "Task": title,
                        "Training": info["train"][key],
                        "Original test": f"{ref['correct']} / {ref['total']}",
                        "Expanded test": f"{held['correct']} / {held['total']}",
                    }
                )
            st.table(rows)
            st.caption(
                "Move scores measure agreement with the teaching strategy on held-out rival HP values. "
                "Stats measure three-way comparisons on held-out species. The 10 recap lines were used for training only."
            )
        results = HERE / "benchmark.json"
        if results.exists():
            data = json.loads(results.read_text(encoding="utf-8"))
            st.table(data["games"])
            st.caption(
                f"20 seeded games · {data['legal']} legal decisions · {data['median_ms']:.2f} ms median warm latency on the training machine."
            )
        st.markdown(
            "[PokéAPI training data](https://github.com/PokeAPI/pokeapi/tree/master/data/v2/csv) · Local arena simulator"
        )


def show_coach(arena):
    if not installed():
        st.info(
            "Reference mode · Restore the Vesper weights and report to enable local predictions."
        )
    else:
        report = json.loads((HERE / "vesper.json").read_text(encoding="utf-8"))
        st.html(f"""
        <div class="vesper-strip">
          <b>VESPER <span>01</span></b>
          <span>{report["parameters"]:,} parameters</span>
          <span>{sum(report["train"].values()):,} training examples</span>
          <span>Local inference</span>
        </div>""")
    left, right = st.columns([1.15, 1])
    with right:
        with st.container(border=True):
            _review(arena)
        lineup = _team()
        _dex()
    with left:
        with st.container(border=True):
            _chat(arena, lineup)
        _training()
