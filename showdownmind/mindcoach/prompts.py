"""Shared training and inference encodings. No model dependencies."""

import json
from itertools import product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
DEX = json.loads((HERE.parent / "dashboard/assets/pokedex.json").read_text(encoding="utf-8"))
KEYS = ("quick", "heavy", "precise")
HITS = (16, 34, 25)
ODDS = (1.0, 0.75, 0.92)


def prompt(hp, target, last):
    def reach(n):
        return "".join(k for k, hit in zip("ABC", HITS) if n * hit >= target) or "none"

    return f"battle self@{hp} rival@{target} last_{last} one_{reach(1)} two_{reach(2)} answer"


def teacher(target):
    """Prioritise immediate KO, then KO within two repeated attacks, then damage."""

    def value(i):
        d, p = HITS[i], ODDS[i]
        return (p if d >= target else 0, p * p if 2 * d >= target else 0, p * min(d, target))

    return max(range(3), key=value)


def examples():
    rng = Random(72)
    # Split by target HP so no held-out target occurs in the battle training set.
    for low, high in [(1, 16), (17, 25), (26, 34), (35, 50), (51, 68), (69, 240)]:
        for target, _ in product(rng.sample(range(low, high + 1), 9), range(2)):
            yield (
                "battle",
                target % 4 == 0,
                prompt(rng.randint(1, 240), target, rng.choice((*KEYS, "none"))),
                teacher(target),
            )
    for i, (name, data) in enumerate(DEX.items()):
        for stats in (
            ("attack", "defense", "speed"),
            ("hp", "attack", "speed"),
            ("special-attack", "special-defense", "speed"),
        ):
            values = [data["stats"][k] for k in stats]
            yield (
                "dex",
                i % 4 == 0,
                dex_prompt(name, stats),
                max(range(3), key=values.__getitem__),
            )


def compare_prompt(values):
    return "highest " + " ".join(f"{k}@{n}" for k, n in zip("abc", values)) + " answer"


def dex_prompt(name, stats):
    return compare_prompt([DEX[name]["stats"][k] for k in stats])
