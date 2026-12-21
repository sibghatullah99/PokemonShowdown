"""Format inputs for both training and prediction."""

import json
from itertools import product
from pathlib import Path
from random import Random

from showdownmind.core.rules import ACTIONS, MAX_HP

HERE = Path(__file__).resolve().parent
DEX = json.loads((HERE.parent / "dashboard/assets/pokedex.json").read_text(encoding="utf-8"))
KEYS = tuple(move.identifier for move in ACTIONS)
HITS = tuple(move.expected_damage for move in ACTIONS)
ODDS = tuple(move.accuracy for move in ACTIONS)


def prompt(hp, target, last):
    def reach(n):
        return "".join(k for k, hit in zip("ABC", HITS) if n * hit >= target) or "none"

    return f"battle self@{hp} rival@{target} last_{last} one_{reach(1)} two_{reach(2)} answer"


def teacher(target):
    """Prefer a knockout in one hit, then two hits, then expected damage."""

    def value(i):
        d, p = HITS[i], ODDS[i]
        return (p if d >= target else 0, p * p if 2 * d >= target else 0, p * min(d, target))

    return max(range(len(ACTIONS)), key=value)


def examples():
    rng = Random(72)
    # Hold out whole HP values to avoid training on test cases.
    for low, high in [(1, 16), (17, 25), (26, 34), (35, 50), (51, 68), (69, MAX_HP)]:
        for target, _ in product(rng.sample(range(low, high + 1), 9), range(2)):
            yield (
                "battle",
                target % 4 == 0,
                prompt(rng.randint(1, MAX_HP), target, rng.choice((*KEYS, "none"))),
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
