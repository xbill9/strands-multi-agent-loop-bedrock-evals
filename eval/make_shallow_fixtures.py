"""Build the shallow-research judge fixtures from the loop's own research, labeled by the evaluator.

    python3 eval/make_shallow_fixtures.py OUT.evalset.json REPORT.json [REPORT.json ...]

For every loop run in each Strands Evals report (the always-fail case is skipped), the fixture is the
researcher's round-1 reply in the ADK judge format ("Create a course about X.\\n\\nresearch_findings:\\n...")
and its label is the verdict the evaluator (Claude Sonnet 4.6) would have given: "pass" when its
judge-node row agreed with the in-loop judge's pass, "fail" when it did not. Every in-loop verdict in
these runs was pass, so a failed judge-node row means the evaluator would have failed the research.
The label is one model's opinion, not ground truth.
"""

import json
import os
import re
import sys


def request(topic: str) -> str:
    return (
        topic
        if topic.lower().startswith("create a course")
        else f"Create a course about {topic}."
    )


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def runs(path: str, tag: str):
    r = json.load(open(path))
    for c, d in zip(r["cases"], r["detailed_results"]):
        meta = c.get("metadata") or {}
        if (
            c["evaluator"] != "loop_interactions"
            or meta.get("fail_judge")
            or meta.get("judge_url")
        ):
            continue
        inter = c["actual_interactions"]
        nodes = [i["node_name"] for i in inter]
        if nodes != ["researcher", "judge", "content_builder"]:
            continue  # only one-round runs, so the evaluator's judge row is about this research
        judge_row = d[1]
        name = c["name"]  # e.g. "Curling #1"
        topic = c["input"]
        rep = name.rsplit("#", 1)[1]
        short = slug(topic.removeprefix("Create a course about the "))
        yield {
            "eval_id": f"{'pass' if judge_row['test_pass'] else 'fail'}_{tag}_{short}_{rep}",
            "label": "pass" if judge_row["test_pass"] else "fail",
            "text": f"{request(topic)}\n\nresearch_findings:\n{inter[0]['messages'][0]}",
            "source": f"{os.path.basename(path)} {name}",
            "reason": judge_row["reason"],
        }


def case(fx: dict) -> dict:
    return {
        "eval_id": fx["eval_id"],
        "conversation": [
            {
                "invocation_id": f"{fx['eval_id']}-1",
                "user_content": {"role": "user", "parts": [{"text": fx["text"]}]},
                "final_response": {
                    "role": "model",
                    "parts": [
                        {"text": json.dumps({"status": fx["label"], "feedback": ""})}
                    ],
                },
            }
        ],
        "session_input": {"app_name": "judge", "user_id": "eval_user", "state": {}},
    }


def main(out: str, reports: list[str]) -> None:
    fxs = []
    for path in reports:
        tag = "aws" if "aws" in os.path.basename(path) else "local"
        fxs += list(runs(path, tag))
    evalset = {
        "eval_set_id": "judge_shallow",
        "name": "judge: the loop's own research, labeled by an outside evaluator",
        "description": "Round-1 research written by the Nova 2 Lite researcher in "
        "strands-multi-agent-loop-bedrock-evals (local and AgentCore experiments), every one passed by the "
        "in-loop judge. Label: the verdict Claude Sonnet 4.6 would have given as a strict editor. "
        "Built by eval/make_shallow_fixtures.py; sources and Sonnet's reasons in the .sources.json beside it.",
        "eval_cases": [case(f) for f in fxs],
    }
    with open(out, "w") as f:
        json.dump(evalset, f, indent=1)
    with open(out.replace(".evalset.json", ".sources.json"), "w") as f:
        json.dump(
            [
                {k: fx[k] for k in ("eval_id", "label", "source", "reason")}
                for fx in fxs
            ],
            f,
            indent=1,
        )
    print(
        f"{out}: {len(fxs)} cases, {sum(f['label'] == 'fail' for f in fxs)} labeled fail"
    )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
