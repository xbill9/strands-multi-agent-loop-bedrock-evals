"""Offline tests of the LoopShape evaluator in eval/experiment.py. No model, no network."""

import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agents"))
sys.path.insert(0, os.path.join(ROOT, "eval"))
from strands_evals.types.evaluation import EvaluationData  # noqa: E402

from experiment import LoopShape, interactions  # noqa: E402


def shape(steps, course="# T"):
    case = EvaluationData[str, str](
        input="t", actual_output=course, actual_trajectory=steps
    )
    return LoopShape().evaluate(case)[0].test_pass


class Shape(unittest.TestCase):
    def test_pass_first_round(self):
        self.assertTrue(shape(["researcher", "judge:pass", "content_builder"]))

    def test_three_fails_no_course(self):
        self.assertTrue(shape(["researcher", "judge:fail"] * 3, course=""))

    def test_course_after_fail_verdict(self):
        self.assertFalse(shape(["researcher", "judge:fail", "content_builder"]))

    def test_no_course_after_pass(self):
        self.assertFalse(shape(["researcher", "judge:pass"], course=""))

    def test_four_rounds(self):
        self.assertFalse(shape(["researcher", "judge:fail"] * 4, course=""))

    def test_judge_skipped(self):
        self.assertFalse(
            shape(["researcher", "researcher", "judge:pass", "content_builder"])
        )

    def test_error_verdict_stops_without_course(self):
        self.assertTrue(shape(["researcher", "judge:error"], course=""))


class Interactions(unittest.TestCase):
    def test_dependencies(self):
        stages = [
            ("researcher", 1, "r1"),
            ("judge", 1, "f"),
            ("researcher", 1, "r2"),
            ("judge", 1, "p"),
            ("content_builder", 1, "c"),
        ]
        deps = [
            (i["node_name"], i["dependencies"], i["messages"])
            for i in interactions(stages)
        ]
        self.assertEqual(
            deps,
            [
                ("researcher", [], ["r1"]),
                ("judge", ["researcher"], ["f"]),
                ("researcher", ["judge"], ["r2"]),
                ("judge", ["researcher"], ["p"]),
                ("content_builder", ["researcher", "judge"], ["c"]),
            ],
        )


if __name__ == "__main__":
    unittest.main()
