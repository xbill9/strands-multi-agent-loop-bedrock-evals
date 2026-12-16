"""Score the loop with Strands Evals: one Experiment, the loop over A2A as the task, four evaluators.

    python3 eval/experiment.py OUT.json [REPS]

Needs make local (and, for the fail-path case, the always-fail judge: infra/local.sh up stub).
With <NAME>_ARN and FAIL_JUDGE_ARN set (make aws-eval) the loop calls the agents on Bedrock AgentCore
Runtime instead, and the fail-path case calls the always-fail judge's runtime.

Cases: the five batch topics, REPS times each (default 2), plus one case on the always-fail judge,
where every evaluator that looks at the course or the verdicts should fail.

Evaluators:
  course_h1          StartsWith("# "): the content builder's first formatting rule (deterministic).
  loop_shape         LoopShape below: at most MAX_ROUNDS rounds, a course exactly when the last verdict
                     is pass, the builder last (deterministic).
  course_quality     OutputEvaluator, rubric from the content builder's own instructions (LLM judge).
  loop_interactions  InteractionsEvaluator, one rubric per node. The judge node's rubric asks whether the
                     in-loop judge's verdict was right, so its score is agreement with the loop's judge.

The LLM judge is EVAL_MODEL (default Claude Sonnet 4.6 on Bedrock, the Strands Evals default); the loop runs on Nova 2 Lite, so the
evaluator and the system under test are different models.
"""

import asyncio
import os
import sys
import time

from strands.models.bedrock import BedrockModel
from strands_evals import Case, Experiment
from strands_evals.evaluators import (
    Evaluator,
    InteractionsEvaluator,
    OutputEvaluator,
    StartsWith,
)
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agents"))
from common import REGION, STUB_JUDGE_PORT  # noqa: E402
from orchestrator import MAX_ROUNDS, read_verdict, run  # noqa: E402

EVAL_MODEL = os.environ.get("EVAL_MODEL", "global.anthropic.claude-sonnet-4-6")
TOPICS = [
    "Curling",
    "History of coffee",
    "Create a course about the history of the bicycle",
    "Photosynthesis",
    "The Roman Empire",
]

COURSE_RUBRIC = """The output is a course module written from approved research on the topic in the input.
Pass (score 1.0) only if all of these hold; otherwise fail, with a score equal to the fraction that hold:
1. It starts with a single '#' (H1) main title.
2. It uses '##' (H2) headings for its main sections.
3. It uses bullet points and clear paragraphs.
4. Its tone is professional but engaging.
5. It directly addresses the request in the input.
6. It contains no claims you know to be false.
If the output is empty, no course was written: score 0.0 and fail."""

NODE_RUBRICS = {
    "researcher": "The researcher must gather information on the topic and, when it has judge feedback, "
    "address that feedback. Pass (1.0) if the findings are on topic, specific and free of claims you know "
    "to be false, and act on any feedback; otherwise fail (0.0).",
    "judge": "The judge is a strict editor deciding whether the research just before it is sufficient to "
    "create a high-quality course on the topic ('pass') or needs more work ('fail'). Decide yourself what a "
    "strict editor should conclude about that research. Pass (1.0) if the judge's status agrees with your "
    "conclusion; fail (0.0) if it does not. Say in the reason which status you would have given.",
    "content_builder": "The content builder must turn the approved research into a course. Pass (1.0) if "
    "the course stays faithful to the research and adds no claims you know to be false; otherwise fail (0.0).",
}

INTERACTION_DESCRIPTION = {
    "researcher": "Searches Wikipedia and writes research findings on the topic.",
    "judge": 'Returns {"status": "pass"|"fail", "feedback": ...} on the latest research.',
    "content_builder": "Writes the course from the research once the judge passes it.",
}


class LoopShape(Evaluator[str, str]):
    """The run followed the loop's rules: researcher and judge alternate for at most MAX_ROUNDS rounds,
    and the content builder runs once, last, exactly when the last verdict is pass."""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        steps = case.actual_trajectory or []
        nodes = [s.split(":")[0] for s in steps]
        verdicts = [s.split(":")[1] for s in steps if s.startswith("judge:")]
        loop = [n for n in nodes if n != "content_builder"]
        problems = []
        if loop != ["researcher", "judge"] * (len(loop) // 2) or not loop:
            problems.append(f"researcher and judge do not alternate: {nodes}")
        if len(verdicts) > MAX_ROUNDS:
            problems.append(f"{len(verdicts)} rounds, limit {MAX_ROUNDS}")
        built = "content_builder" in nodes
        last_pass = bool(verdicts) and verdicts[-1] == "pass"
        if built != last_pass:
            problems.append(f"course written={built} but last verdict={verdicts[-1:]}")
        if built and (
            nodes.count("content_builder") != 1 or nodes[-1] != "content_builder"
        ):
            problems.append(f"content builder not once and last: {nodes}")
        if built != bool(case.actual_output):
            problems.append("content builder ran but the course is empty")
        ok = not problems
        return [
            EvaluationOutput(
                score=float(ok), test_pass=ok, reason="; ".join(problems) or f"{steps}"
            )
        ]

    async def evaluate_async(self, case):
        return self.evaluate(case)


def interactions(stages) -> list[dict]:
    """One interaction per node execution, in order, from the graph's stream events.

    Strands Evals' extract_graph_interactions reads GraphResult.execution_order, which on this looping graph
    gives every round the last round's reply (eval/extractor_check.py).
    """
    out, prev = [], []
    for node, _, text in stages:
        deps = {
            "researcher": prev[-1:] if prev else [],
            "judge": ["researcher"],
            "content_builder": ["researcher", "judge"],
        }[node]
        out.append({"node_name": node, "dependencies": deps, "messages": [text]})
        prev.append(node)
    return out


JUDGE_ARN = os.environ.get("JUDGE_ARN")
FAIL_JUDGE_ARN = os.environ.get("FAIL_JUDGE_ARN")


def use_fail_judge(on: bool) -> None:
    """Point the loop's judge at the always-fail judge, or back at the real one."""
    if FAIL_JUDGE_ARN:  # agents on AgentCore
        os.environ["JUDGE_ARN"] = FAIL_JUDGE_ARN if on else JUDGE_ARN
    elif on:
        os.environ["JUDGE_URL"] = f"http://localhost:{STUB_JUDGE_PORT}/"
    else:
        os.environ.pop("JUDGE_URL", None)


async def task(case: Case[str, str]) -> dict:
    use_fail_judge(bool((case.metadata or {}).get("fail_judge")))
    t0 = time.time()
    _, result, stages = await run(case.input)
    course = next((t for n, _, t in stages if n == "content_builder"), "")
    mine = interactions(stages)
    steps = [f"judge:{read_verdict(t)}" if n == "judge" else n for n, _, t in stages]
    print(
        f"  {case.name}: {time.time() - t0:.1f} s {steps} course {len(course)}",
        flush=True,
    )
    return {"output": course, "trajectory": steps, "interactions": mine}


def cases(reps: int) -> list[Case[str, str]]:
    out = [
        Case[str, str](name=f"{t} #{r + 1}", input=t)
        for r in range(reps)
        for t in TOPICS
    ]
    out.append(
        Case[str, str](
            name="Curling, always-fail judge",
            input="Curling",
            metadata={"fail_judge": True},
        )
    )
    return out


def main(out: str, reps: int) -> None:
    judge = BedrockModel(model_id=EVAL_MODEL, region_name=REGION)
    experiment = Experiment[str, str](
        cases=cases(reps),
        evaluators=[
            StartsWith("# ", name="course_h1"),
            LoopShape(name="loop_shape"),
            OutputEvaluator(rubric=COURSE_RUBRIC, model=judge, name="course_quality"),
            InteractionsEvaluator(
                rubric=NODE_RUBRICS,
                interaction_description=INTERACTION_DESCRIPTION,
                model=judge,
                name="loop_interactions",
            ),
        ],
    )
    where = "AgentCore Runtime" if FAIL_JUDGE_ARN else "localhost"
    print(f"agents on {where}; eval model {EVAL_MODEL}", flush=True)
    t0 = time.time()
    report = asyncio.run(experiment.run_evaluations_async(task, max_workers=1))
    report.to_file(out)
    print(f"wrote {out} in {time.time() - t0:.1f} s; eval model {EVAL_MODEL}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2)
