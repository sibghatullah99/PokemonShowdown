import unittest

from showdownmind.models.matrix_game import PayoffMatrix, ZeroSumNashSolver


class MatrixGameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.solver = ZeroSumNashSolver()

    def test_matching_pennies_has_even_equilibrium(self) -> None:
        game = PayoffMatrix(("heads", "tails"), ("heads", "tails"), ((1, -1), (-1, 1)))
        solution = self.solver.solve(game)
        self.assertAlmostEqual(solution.row_strategy[0], 0.5, places=6)
        self.assertAlmostEqual(solution.row_strategy[1], 0.5, places=6)
        self.assertAlmostEqual(solution.value, 0.0, places=6)

    def test_dominant_row_gets_all_probability(self) -> None:
        game = PayoffMatrix(("safe", "bad"), ("left", "right"), ((4, 3), (1, 0)))
        solution = self.solver.solve(game)
        self.assertAlmostEqual(solution.row_strategy[0], 1.0, places=6)
        self.assertAlmostEqual(solution.value, 3.0, places=6)

    def test_rock_paper_scissors_has_three_way_mixture(self) -> None:
        game = PayoffMatrix(
            ("rock", "paper", "scissors"),
            ("rock", "paper", "scissors"),
            ((0, -1, 1), (1, 0, -1), (-1, 1, 0)),
        )
        solution = self.solver.solve(game)
        for probability in solution.row_strategy:
            self.assertAlmostEqual(probability, 1 / 3, places=6)
        self.assertAlmostEqual(solution.value, 0.0, places=6)

    def test_matrix_rejects_mismatched_shape(self) -> None:
        with self.assertRaises(ValueError):
            PayoffMatrix(("a", "b"), ("x",), ((1,),))

