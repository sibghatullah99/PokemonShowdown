import unittest

from showdownmind.integration.poke_env_adapter import battle_to_state


class FakePokemon:
    def __init__(self, species: str, hp: int, max_hp: int) -> None:
        self.species, self.current_hp, self.max_hp = species, hp, max_hp
        self.status, self.boosts = None, {"atk": 1}


class FakeMove:
    def __init__(self, identifier: str, power: int, accuracy: int = 100) -> None:
        self.id, self.base_power, self.accuracy, self.priority = identifier, power, accuracy, 0


class FakeBattle:
    turn, battle_tag = 3, "battle-local-1"
    active_pokemon = FakePokemon("Pikachu", 70, 100)
    opponent_active_pokemon = FakePokemon("Gyarados", 80, 100)
    available_moves = (FakeMove("thunderbolt", 90), FakeMove("focusblast", 120, 70))


class PokeEnvAdapterTests(unittest.TestCase):
    def test_adapter_maps_battle_without_poke_env_installed(self) -> None:
        state = battle_to_state(FakeBattle())
        self.assertEqual(state.active.name, "Pikachu")
        self.assertEqual(state.opponent.hp, 80)
        self.assertEqual(state.legal_actions[1].identifier, "focusblast")
        self.assertEqual(state.legal_actions[1].accuracy, 0.7)
