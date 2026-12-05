"""SHIFT-S002：排班可行性試作，非正式排班產品。"""
import unittest
from importlib.metadata import version
from ortools.sat.python import cp_model
from fastapi import FastAPI


def solve(workers, demand):
    model = cp_model.CpModel()
    choices = [model.new_bool_var(f"worker_{i}") for i in range(workers)]
    model.add(sum(choices) == demand)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2
    return solver.solve(model)


class SolverTests(unittest.TestCase):
    def test_feasible(self):
        self.assertIn(solve(3, 2), [cp_model.OPTIMAL, cp_model.FEASIBLE])

    def test_insufficient_staff(self):
        self.assertEqual(solve(1, 2), cp_model.INFEASIBLE)

    def test_framework_can_initialize_without_exposing_an_endpoint(self):
        app = FastAPI(title="ShiftFlow 技術試作")
        self.assertEqual(app.title, "ShiftFlow 技術試作")
        print("FastAPI", version("fastapi"), "OR-Tools", version("ortools"))


if __name__ == "__main__":
    unittest.main()
