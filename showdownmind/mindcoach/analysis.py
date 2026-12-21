"""Retrieve facts from the current match, the local dex and the team solver."""

import re
from collections import Counter

from showdownmind.core.types import BattleState, Combatant
from showdownmind.dashboard.arena import ACTIONS, MAX_HP, MOVES, TURN_LIMIT, Arena
from showdownmind.mindcoach.corpus import STATS, species_rows
from showdownmind.mindcoach.prompts import DEX, HERE, compare_prompt, teacher
from showdownmind.mindcoach.runtime import MindCoach, model
from showdownmind.team.csp_builder import CSPTeamBuilder, TeamConstraints, load_catalog


def alternatives(arena: Arena, number: int):
    turn = arena.turns[number - 1]
    before = arena.turns[number - 2].hp if number > 1 else (MAX_HP, MAX_HP)
    return {MOVES[a.identifier]: turn.alternate_hp(before, a) for a in ACTIONS}


def team(coverage, limit):
    catalog = load_catalog(HERE.parents[1] / "data/example_team_catalog.json")
    solver = CSPTeamBuilder(catalog, TeamConstraints(6, frozenset(coverage), 6, limit))
    return solver.build()


def summary(arena):
    hp, rival = arena.hp
    turns = arena.turns
    text = [
        f"P1 {arena.matchup.species[0]} has {hp} HP. P2 {arena.matchup.species[1]} has {rival} HP."
    ]
    if turns:
        last = turns[-1]
        text.append(
            f"Turn {last.number}. "
            + " ".join(
                f"P{i + 1} used {MOVES[d.action.identifier]} for {last.damage[i]} damage."
                for i, d in enumerate(last.decisions)
            )
        )
        counts = Counter(t.decisions[1].action.identifier for t in turns)
        common, n = counts.most_common(1)[0]
        text.append(f"P2 used {MOVES[common]} on {n} of {len(turns)} turns.")
    if arena.ended:
        outcome = "Draw" if hp == rival else "P1 won" if hp > rival else "P2 won"
        misses = [sum(t.damage[i] == 0 for t in turns) for i in range(2)]
        text.append(f"{outcome}. P1 missed {misses[0]} attacks and P2 missed {misses[1]}.")
        swings = [(t.damage[0] - t.damage[1], t.number) for t in turns]
        swing, index = max(swings, key=lambda pair: abs(pair[0]))
        text.append(f"Biggest raw damage difference for P1 was {swing:+d} on turn {index}.")
    else:
        action = ACTIONS[teacher(rival)]
        text.append(
            f"Suggested P1 attack is {MOVES[action.identifier]} "
            f"({action.expected_damage:.0f} damage, {action.accuracy:.0%} accuracy)."
        )
        if rival <= action.expected_damage:
            text.append("A hit can knock out P2 this turn.")
        elif rival <= 2 * action.expected_damage:
            text.append("Two hits in a row can knock out P2.")
        else:
            text.append("It has the highest average damage per turn.")
    return " ".join(text)


CATALOG = {row["name"]: {stat: int(row[stat]) for stat in STATS} for row in species_rows()}
CATALOG.update({name: row["stats"] for name, row in DEX.items()})


def dex_entry(name):
    if name not in DEX:
        stats = ", ".join(f"{k} {v}" for k, v in CATALOG[name].items())
        return f"{name.title()} base stats are {stats}."
    entry = DEX[name]
    stats = ", ".join(f"{k} {v}" for k, v in entry["stats"].items())
    return (
        f"{name.title()} is {' / '.join(entry['types'])}. "
        f"Abilities include {', '.join(entry['abilities'])}. Base stats are {stats}."
    )


def suggest(arena):
    """Score P1's position without touching the live agents or either RNG."""
    policy = MindCoach()
    if arena.turns:
        policy.observe_opponent_action(arena.turns[-1].decisions[1].action)
    actors = [Combatant(name, hp, MAX_HP) for name, hp in zip(arena.matchup.species, arena.hp)]
    state = BattleState(len(arena.turns) + 1, actors[0], actors[1], ACTIONS)
    choice = policy.choose_action(state)
    move = choice.action
    left = max(0, arena.hp[1] - int(move.expected_damage))
    outcome = f"leaves P2 at {left} HP" if left else "knocks P2 out"
    sentence = model.explain(*arena.hp, policy.last, move.identifier)
    return f"{sentence or 'I’d play ' + MOVES[move.identifier] + '.'} It has {move.accuracy:.0%} accuracy and a hit {outcome}."


def rank_stats(name, stats):
    values = [CATALOG[name][k] for k in stats]
    scores = model.ask(prompt=compare_prompt(values))
    predicted = scores.index(max(scores))
    actual = values.index(max(values))
    return (
        f"Vesper picked {stats[predicted]} for {name.title()}. "
        f"The highest value among {', '.join(stats)} is {values[actual]} "
        f"({stats[actual]})."
    )


def retrieve(arena, question, lineup=()):
    query = question.lower().replace("-", " ")
    match = re.search(r"turn\s*#?(\d+)", query)
    if match or any(w in query for w in ("what if", "instead", "alternative", "last turn")):
        number = int(match[1]) if match else len(arena.turns)
        if not 1 <= number <= len(arena.turns):
            return "Battle log", "That turn has not been played yet."
        turn = arena.turns[number - 1]
        results = ", ".join(f"{k} leaves {v} HP" for k, v in alternatives(arena, number).items())
        return "Battle log", (
            f"With the same P1 roll on turn {number}, {results} for P2. "
            f"P1 used {MOVES[turn.decisions[0].action.identifier]} against "
            f"P2’s {MOVES[turn.decisions[1].action.identifier]} and ends at "
            f"{turn.hp[0]} HP in all three cases."
        )
    if "scout" in query or "habit" in query or "predict" in query:
        if not arena.turns:
            return "Opponent habits", "Play a turn first so I can see P2’s choices."
        counts = Counter(t.decisions[1].action.identifier for t in arena.turns)
        return "Opponent habits", " ".join(
            f"P2 used {MOVES[key]} on {n} of {len(arena.turns)} turns."
            for key, n in counts.most_common()
        )
    if not arena.ended and any(
        w in query
        for w in (
            "should i",
            "recommend",
            "best move",
            "next move",
            "play next",
            "what move",
            "which move",
        )
    ):
        return "Next move", summary(arena)
    if "team" in query:
        return "Team solver", (
            "Selected team includes "
            + ", ".join(f"{p.name} ({'/'.join(sorted(p.types))})" for p in lineup)
            if lineup
            else "No team satisfies the current constraints. Relax a constraint."
        )
    words = re.findall(r"[a-z0-9]+", query)
    found = []
    for i in range(len(words)):
        for size in (3, 2, 1):
            slug = "-".join(words[i : i + size])
            if slug in CATALOG:
                found.append(slug)
                break
    names = list(dict.fromkeys(found))
    if names and not any(w in query for w in ("move", "attack next", "win", "lost", "lose")):
        if any(w in query for w in ("highest", "strongest", "best stat")):
            return "Stat comparison", names[0]
        for k in sorted(STATS, key=len, reverse=True):
            if re.search(r"\b" + k.replace("-", " ") + r"\b", query):
                return "PokéAPI", " ".join(
                    f"{name.title()} has base {k} {CATALOG[name][k]}." for name in names[:2]
                )
        return "PokéAPI", " ".join(dex_entry(name) for name in names[:2]) + (
            " The arena uses identical HP and attacks for all species."
        )
    if any(w in query for w in ("rules", "accuracy", "damage", "quick", "power", "sure")):
        return "Arena rules", (
            f"Both attacks resolve simultaneously. Each starts with {MAX_HP} HP. "
            "Quick Jab deals 16 at 100% accuracy, Power Strike 34 at 75%, Sure Shot 25 at 92%. "
            f"A knockout ends the battle. At {TURN_LIMIT} turns higher HP wins. Ties are draws."
        )
    return "Live arena", summary(arena)
