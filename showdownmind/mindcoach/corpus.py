"""Deterministic supervised language corpus. Only the answer tokens incur loss."""

import csv
from itertools import combinations, product
from random import Random

from showdownmind.mindcoach.prompts import DEX, HERE, KEYS, compare_prompt, prompt, teacher

STATS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
LABELS = ("a", "b", "c")
TITLES = ("Quick Jab", "Power Strike", "Sure Shot")
COMMENTS = (
    ("My Quick Jab landed.",),
    ("My Power Strike connected.", "My Power Strike missed."),
    ("My Sure Shot found its mark.", "My Sure Shot missed."),
)
OUTCOMES = ("Your attack missed.", "Your attack connected.")


def reason(target):
    if target <= 16:
        return "Quick Jab can finish this without risking a miss."
    if target <= 25:
        return "Sure Shot has the best chance of a knockout this turn."
    if target <= 34:
        return "Only Power Strike can finish this in one hit."
    if target <= 50:
        return "Two Sure Shot hits can finish this with less risk."
    if target <= 68:
        return "Power Strike is the only move with a two hit finish."
    return "Power Strike offers the most damage on average."


def recap(move, landed, enemy_hit):
    return f"recap {move} {'hit' if landed else 'miss'} rival_{int(enemy_hit)} answer"


def commentary(move, landed, enemy_hit):
    return COMMENTS[KEYS.index(move)][int(not landed)] + " " + OUTCOMES[int(enemy_hit)]


def species_rows():
    with (HERE / "species.csv").open(encoding="utf-8") as file:
        yield from csv.DictReader(file)


def corpus():
    rng = Random(2026)
    # Keep all original test species out of the expanded training set as well.
    reserved = set(list(DEX)[::4])
    for target in range(1, 241):
        for last in ("none", *KEYS):
            for hp in rng.sample(range(1, 241), 4):
                label = KEYS[teacher(target)]
                yield (
                    "battle",
                    target % 4 == 0,
                    prompt(hp, target, last),
                    label + " " + reason(target),
                )
    for row in species_rows():
        test = row["name"] in reserved or int(row["species_id"]) % 10 == 0
        seen = set()
        for stats in combinations(STATS, 3):
            values = [int(row[k]) for k in stats]
            rng.shuffle(values)
            if tuple(values) in seen:
                continue
            seen.add(tuple(values))
            label = LABELS[values.index(max(values))]
            yield ("dex", test, compare_prompt(values), label)
    for move, landed, other in product(KEYS, (False, True), (False, True)):
        if move == "quick" and not landed:
            continue
        yield ("recap", False, recap(move, landed, other), commentary(move, landed, other))


def encode(text, ids):
    tokens, values = [], []
    for word in text.split():
        key, _, raw = word.partition("@")
        tokens.append(ids[key])
        values.append((float(raw) - 90) / 80 if raw else 0.0)
    return tokens, values
