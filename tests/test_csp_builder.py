import unittest
from pathlib import Path

from showdownmind.team.csp_builder import CSPTeamBuilder, PokemonCandidate, TeamConstraints, load_catalog


def candidate(name: str, types: set[str], coverage: set[str], weaknesses: set[str]) -> PokemonCandidate:
    return PokemonCandidate(name, frozenset(types), frozenset(coverage), frozenset(weaknesses))


class CSPTeamBuilderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalogue = (
            candidate("A", {"fire"}, {"steel"}, {"water"}),
            candidate("B", {"water"}, {"fire"}, {"grass"}),
            candidate("C", {"grass"}, {"water"}, {"fire"}),
            candidate("D", {"electric"}, {"water", "flying"}, {"ground"}),
            candidate("E", {"ground"}, {"electric"}, {"ice"}),
            candidate("F", {"fairy"}, {"dragon"}, {"poison"}),
            candidate("G", {"steel"}, {"fairy"}, {"fire"}),
        )

    def test_builder_returns_unique_team_that_meets_constraints(self) -> None:
        constraints = TeamConstraints(
            team_size=4,
            required_coverage=frozenset({"fire", "water", "dragon"}),
            min_distinct_types=4,
            max_shared_weakness=2,
        )
        builder = CSPTeamBuilder(self.catalogue, constraints)
        team = builder.build()
        self.assertEqual(len(team), 4)
        self.assertEqual(len({member.name for member in team}), 4)
        coverage = set().union(*(member.offensive_coverage for member in team))
        self.assertTrue(constraints.required_coverage <= coverage)
        self.assertGreater(builder.statistics.nodes_explored, 0)

    def test_unsatisfiable_coverage_raises_clear_error(self) -> None:
        builder = CSPTeamBuilder(
            self.catalogue,
            TeamConstraints(team_size=3, required_coverage=frozenset({"unknown"}), min_distinct_types=3),
        )
        with self.assertRaises(ValueError):
            builder.build()
        self.assertGreater(builder.statistics.forward_prunes, 0)

    def test_example_catalogue_loads(self) -> None:
        path = Path(__file__).parents[1] / "data" / "example_team_catalog.json"
        catalogue = load_catalog(path)
        self.assertGreaterEqual(len(catalogue), 6)
        self.assertEqual(catalogue[0].name, "Garchomp")
