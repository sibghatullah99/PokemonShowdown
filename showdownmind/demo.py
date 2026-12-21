"""Compare the agents on the same offline turn."""

from showdownmind.agents import (
    ExpectiminimaxAgent,
    MaxDamageAgent,
    NashAgent,
    OpponentAdaptiveAgent,
    RandomAgent,
)
from showdownmind.core.types import Action, BattleState, Combatant


def sample_state() -> BattleState:
    return BattleState(
        turn=1,
        active=Combatant("Pikachu", hp=100, max_hp=100),
        opponent=Combatant("Gyarados", hp=150, max_hp=150),
        legal_actions=(
            Action("thunderbolt", expected_damage=120, accuracy=1.0),
            Action("quickattack", expected_damage=20, accuracy=1.0, priority=1),
            Action("focusblast", expected_damage=160, accuracy=0.7),
        ),
        battle_id="milestone-1-demo",
    )


def main() -> None:
    state = sample_state()
    for agent in (
        RandomAgent(seed=42), MaxDamageAgent(), ExpectiminimaxAgent(max_depth=2), NashAgent(seed=42),
        OpponentAdaptiveAgent(),
    ):
        decision = agent.choose_action(state)
        print(f"{agent.name}: {decision.action.identifier} — {decision.rationale}")


if __name__ == "__main__":
    main()

