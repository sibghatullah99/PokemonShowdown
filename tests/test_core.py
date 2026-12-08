import unittest

from showdownmind.core.simulator import apply_damage_action
from showdownmind.core.types import Action, BattleState, Combatant


class BattleStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = BattleState(
            turn=1,
            active=Combatant("A", 30, 100),
            opponent=Combatant("B", 40, 100),
            legal_actions=(Action("hit", expected_damage=45),),
        )

    def test_combatant_rejects_invalid_hp(self) -> None:
        with self.assertRaises(ValueError):
            Combatant("Invalid", 101, 100)

    def test_state_requires_at_least_one_legal_action(self) -> None:
        with self.assertRaises(ValueError):
            BattleState(1, Combatant("A", 1, 1), Combatant("B", 1, 1), ())

    def test_simulator_reduces_hp_without_going_below_zero(self) -> None:
        next_state = apply_damage_action(self.state, "hit")
        self.assertEqual(next_state.turn, 2)
        self.assertEqual(next_state.opponent.hp, 0)

    def test_simulator_rejects_illegal_action(self) -> None:
        with self.assertRaises(ValueError):
            apply_damage_action(self.state, "not-a-move")

