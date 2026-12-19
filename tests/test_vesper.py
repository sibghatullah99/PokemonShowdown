"""Exercise the actual shipped checkpoint and the simulator together."""

import json
import subprocess
import sys
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from showdownmind.dashboard.arena import ACTIONS, HUMAN, Arena, Matchup
from showdownmind.mindcoach.analysis import CATALOG, rank_stats, retrieve, suggest
from showdownmind.mindcoach.corpus import LABELS, corpus, reason, species_rows
from showdownmind.mindcoach.inference import REPORT, decoder
from showdownmind.mindcoach.prompts import KEYS, examples, prompt, teacher
from showdownmind.mindcoach.runtime import NAME, installed


class CoreTests(unittest.TestCase):
    def test_classic_arena_without_site_packages(self):
        script = """
from showdownmind.dashboard.arena import Arena, Matchup
from showdownmind.mindcoach.runtime import installed
assert not installed()
arena = Arena(Matchup(engines=("Random", "Max-Damage")))
arena.advance()
assert len(arena.turns) == 1
"""
        subprocess.run([sys.executable, "-S", "-c", script], check=True)


@unittest.skipUnless(find_spec("numpy"), "Vesper tests require the dashboard or dev extras")
class VesperTests(unittest.TestCase):
    def test_reference_scores_match_the_bundled_report(self):
        self.assertTrue(installed())
        counts = {"battle": 0, "dex": 0}
        for group, test, question, label in examples():
            if test:
                scores = decoder().scores(question)
                self.assertAlmostEqual(sum(scores), 1, places=5)
                counts[group] += scores.index(max(scores)) == label
        report = json.loads(REPORT.read_text())["reference"]
        self.assertEqual(counts, {g: s["correct"] for g, s in report.items()})

    def test_training_rows_and_evaluation_are_disjoint(self):
        rows = list(corpus())
        test = {r[2] for r in rows if r[1]}
        test.update(r[2] for r in examples() if r[1])
        training = [r for r in rows if not r[1] and r[2] not in test]
        self.assertEqual(len(training), sum(json.loads(REPORT.read_text())["train"].values()))
        self.assertEqual(len(list(species_rows())), 1025)
        self.assertEqual(len(LABELS), 3)

    def test_decoder_generates_both_actions_and_explanations(self):
        for hp in (1, 16, 17, 25, 26, 34, 35, 50, 51, 68, 69, 240):
            text = decoder().generate(prompt(112, hp, "heavy"))
            self.assertEqual(text, KEYS[teacher(hp)] + " " + reason(hp))
        for group, _, question, response in corpus():
            if group == "recap":
                self.assertEqual(decoder().generate(question), response)

    def test_match_reaches_knockout_without_external_model(self):
        arena = Arena(Matchup(engines=(HUMAN, NAME)))
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected child")):
            self.assertIn("Power Strike", suggest(arena))
            while not arena.ended:
                arena.advance(assist=True)
        for t in arena.turns:
            self.assertIn(t.decisions[1].action, ACTIONS)
            self.assertIn("Vesper", t.decisions[1].rationale)

    def test_extended_catalog_and_ranking(self):
        self.assertEqual(CATALOG["mewtwo"]["speed"], 130)
        self.assertIn("130", retrieve(Arena(), "Mewtwo speed?")[1])
        result = rank_stats("mewtwo", ("speed", "attack", "defense"))
        self.assertIn("picked speed", result)
