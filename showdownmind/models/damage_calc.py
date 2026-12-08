"""A small, documented damage estimator for look-ahead.

The live game remains authoritative. This model estimates only the parts useful
for teaching search: attacking stats, STAB, type effectiveness, accuracy, and a
bounded damage roll. It deliberately excludes abilities, items, weather, and
special move effects.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DamageEstimate:
    minimum: int
    maximum: int
    expected: float
    hit_probability: float

    @property
    def expected_on_turn(self) -> float:
        """Expected damage after accounting for a miss."""
        return self.expected * self.hit_probability


class DamageCalculator:
    """Simplified version of the standard Pokemon damage formula."""

    def estimate(
        self,
        *,
        level: int,
        power: int,
        attack: int,
        defense: int,
        stab: bool = False,
        type_effectiveness: float = 1.0,
        accuracy: float = 1.0,
        critical: bool = False,
    ) -> DamageEstimate:
        if level < 1 or power < 1 or attack < 1 or defense < 1:
            raise ValueError("level, power, attack, and defense must be positive")
        if not 0 <= accuracy <= 1:
            raise ValueError("accuracy must be between 0 and 1")
        if type_effectiveness < 0:
            raise ValueError("type_effectiveness cannot be negative")

        # Integer flooring mirrors the shape of the official formula without
        # claiming exact game-engine parity.
        base = ((2 * level // 5 + 2) * power * attack // defense) // 50 + 2
        modifier = (1.5 if stab else 1.0) * type_effectiveness * (1.5 if critical else 1.0)
        maximum = max(1, int(base * modifier)) if type_effectiveness else 0
        minimum = int(maximum * 0.85)
        expected = (minimum + maximum) / 2
        return DamageEstimate(minimum, maximum, expected, accuracy)

