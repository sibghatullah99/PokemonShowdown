import unittest
from unittest.mock import patch

from showdownmind.core.types import BattleState, Combatant
from showdownmind.dashboard.arena import ACTIONS, HUMAN, MAX_HP, MOVES, Arena, Matchup
from showdownmind.experiments.tournament import default_roster
from showdownmind.mindcoach.analysis import alternatives, retrieve, suggest, summary, team
from showdownmind.mindcoach.prompts import DEX, KEYS, examples, teacher
from showdownmind.mindcoach.runtime import NAME, MindCoach, ModelError, model


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.match = Matchup(engines=(HUMAN, "Opponent-Adaptive"))

    def test_human_requires_legal_move(self):
        arena = Arena(self.match)
        with self.assertRaises(ValueError):
            arena.advance()
        with self.assertRaises(ValueError):
            arena.finish()
        with self.assertRaises(ValueError):
            Arena().advance(ACTIONS[0])
        self.assertEqual(arena.turns, [])

    def test_counterfactual_matches_seeded_replay(self):
        original = Arena(self.match)
        original.advance(ACTIONS[0])
        original.advance(ACTIONS[1])
        cases = alternatives(original, 2)
        for move in ACTIONS:
            alternate = Arena(self.match)
            alternate.advance(ACTIONS[0])
            alternate.advance(move)
            self.assertEqual(cases[MOVES[move.identifier]], alternate.hp[1])
            self.assertEqual(alternate.hp[0], original.hp[0])
            self.assertEqual(original.turns[-1].decisions[1], alternate.turns[-1].decisions[1])

    def test_auto_play_and_manual_turns_share_the_same_match(self):
        arena = Arena(self.match)
        arena.advance(ACTIONS[2])
        arena.advance(assist=True)
        arena.advance(ACTIONS[0])
        self.assertEqual(arena.turns[0].decisions[0].action, ACTIONS[2])
        self.assertIn("Auto play", arena.turns[1].decisions[0].rationale)
        self.assertEqual(arena.turns[2].decisions[0].action, ACTIONS[0])
        while not arena.ended:
            arena.advance(assist=True)
        manual = Arena(self.match)
        for turn in arena.turns:
            manual.advance(turn.decisions[0].action)
            self.assertEqual(manual.hp, turn.hp)
            self.assertEqual(manual.turns[-1].rolls, turn.rolls)
        count = len(arena.turns)
        arena.advance(assist=True)
        self.assertEqual(len(arena.turns), count)

    def test_spectator_auto_play_preserves_both_policies(self):
        watched, skipped = Arena(), Arena()
        while not watched.ended:
            watched.advance(assist=True)
        skipped.finish()
        self.assertEqual(watched.hp, skipped.hp)
        self.assertEqual([t.damage for t in watched.turns], [t.damage for t in skipped.turns])

    def test_player_finish_locks_and_report_is_retrievable(self):
        arena = Arena(self.match)
        while not arena.ended:
            arena.advance(ACTIONS[1])
        count = len(arena.turns)
        arena.advance(ACTIONS[1])
        self.assertEqual(count, len(arena.turns))
        self.assertIn("missed", summary(arena))
        self.assertIn("same P1 roll", retrieve(arena, "What if I used Sure Shot on turn 1?")[1])
        self.assertIn("not been played", retrieve(arena, "turn 100")[1])

    def test_coach_only_sees_prior_player_action(self):
        with patch.object(model, "ask", return_value=[0.1, 0.7, 0.2]) as ask:
            a, b = [Arena(Matchup(engines=(HUMAN, NAME))) for _ in range(2)]
            a.advance(ACTIONS[0])
            b.advance(ACTIONS[1])
            self.assertEqual(ask.call_args_list[0], ask.call_args_list[1])
            a.advance(ACTIONS[2])
            self.assertIn("quick", ask.call_args.kwargs["prompt"])
            self.assertEqual(a.turns[1].decisions[1].action, ACTIONS[1])

    def test_worker_failure_keeps_seed_and_history(self):
        arena = Arena(Matchup(engines=("Random", NAME)))
        comparison = Arena(arena.matchup)
        with (
            patch.object(model, "ask", side_effect=ModelError("unavailable")),
            self.assertRaises(ModelError),
        ):
            arena.advance()
        self.assertFalse(arena.turns)
        with patch.object(model, "ask", return_value=[0, 1, 0]):
            arena.advance()
            comparison.advance()
        self.assertEqual(arena.hp, comparison.hp)
        self.assertEqual(arena.turns[0].decisions[0], comparison.turns[0].decisions[0])

    def test_mask_and_normalize_legal_subset(self):
        actor = Combatant("Player", MAX_HP, MAX_HP)
        state = BattleState(1, actor, actor, (ACTIONS[2], ACTIONS[0]))
        with patch.object(model, "ask", return_value=[0.05, 0.8, 0.15]):
            result = MindCoach().choose_action(state)
        self.assertEqual(result.action, ACTIONS[2])
        self.assertAlmostEqual(result.probabilities["precise"], 0.75)
        self.assertNotIn("heavy", result.probabilities)

    def test_suggestion_scores_player_state_without_advancing(self):
        arena = Arena(self.match)
        arena.advance(ACTIONS[0])
        history = arena.turns.copy()
        self.assertEqual(retrieve(arena, "What should I play next?")[0], "Next move")
        with (
            patch.object(model, "ask", return_value=[0, 0, 1]) as ask,
            patch.object(model, "explain", return_value=""),
        ):
            answer = suggest(arena)
        self.assertIn("Sure Shot", answer)
        self.assertIn("199 HP", answer)
        self.assertIn(history[0].decisions[1].action.identifier, ask.call_args.kwargs["prompt"])
        self.assertEqual(arena.turns, history)


class TrainingTests(unittest.TestCase):
    def test_data_split_and_rules(self):
        self.assertEqual(tuple(a.identifier for a in ACTIONS), KEYS)
        self.assertEqual([teacher(hp) for hp in (16, 17, 26, 35, 51, 240)], [0, 2, 1, 2, 1, 1])
        rows = list(examples())
        self.assertEqual(len(rows), 147)
        train = {row[2] for row in rows if not row[1]}
        self.assertFalse(train.intersection(row[2] for row in rows if row[1]))
        self.assertNotIn(NAME, {spec.name for spec in default_roster()})

    def test_team_and_dex_retrieval(self):
        lineup = team(["water", "dragon", "fire"], 2)
        self.assertEqual(len(lineup), 6)
        self.assertIn(lineup[0].name, retrieve(Arena(), "My team", lineup)[1])
        source, answer = retrieve(Arena(), "Pikachu speed?")
        self.assertIn("API", source)
        self.assertIn(str(DEX["pikachu"]["stats"]["speed"]), answer)
