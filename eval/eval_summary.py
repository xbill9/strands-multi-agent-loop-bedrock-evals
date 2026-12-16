"""Counts for a Strands Evals report written by eval/experiment.py, computed here so the README quotes them.

python3 eval/eval_summary.py [results/eval-report.json]

An evaluator that raises is recorded by Strands Evals as score 0.0, test_pass False, with a reason that
starts "Evaluator error"; those rows are counted as errors here, never as fails.
"""

import json
import sys
from collections import defaultdict

path = sys.argv[1] if len(sys.argv) > 1 else "results/eval-report.json"
r = json.load(open(path))
rows = list(
    zip(r["cases"], r["scores"], r["test_passes"], r["reasons"], r["detailed_results"])
)


def is_error(reason: str) -> bool:
    return (reason or "").startswith("Evaluator error")


def loop_case(c) -> bool:
    meta = c.get("metadata") or {}
    return not (meta.get("fail_judge") or meta.get("judge_url"))


print(f"cases: {len({c['name'] for c, *_ in rows})}, rows: {len(rows)}")
for ev in dict.fromkeys(c["evaluator"] for c, *_ in rows):
    for label, keep in (
        ("loop runs", loop_case),
        ("always-fail judge", lambda c: not loop_case(c)),
    ):
        sel = [
            (c, s, p, why)
            for c, s, p, why, _ in rows
            if c["evaluator"] == ev and keep(c)
        ]
        errs = sum(1 for *_, why in sel if is_error(why))
        ok = [(s, p) for _, s, p, why in sel if not is_error(why)]
        mean = round(sum(s for s, _ in ok) / len(ok), 3) if ok else None
        print(
            f"{ev:18s} {label:18s} pass {sum(p for _, p in ok)} of {len(ok)}, errors {errs}, mean score {mean}"
        )

# Per node, from the InteractionsEvaluator's one result per interaction.
per_node = defaultdict(lambda: defaultdict(list))
for c, s, p, why, detail in rows:
    if c["evaluator"] != "loop_interactions" or is_error(why):
        continue
    group = "loop runs" if loop_case(c) else "always-fail judge"
    for inter, out in zip(c["actual_interactions"], detail):
        per_node[group][inter["node_name"]].append(out["test_pass"])
for group, nodes in per_node.items():
    for node, passes in nodes.items():
        print(
            f"loop_interactions  {group:18s} {node:16s} pass {sum(passes)} of {len(passes)}"
        )

# The judge node's rubric asks the evaluator whether the in-loop verdict was right: list the disagreements.
print("judge verdicts the evaluator disagreed with:")
for c, s, p, why, detail in rows:
    if c["evaluator"] != "loop_interactions" or is_error(why):
        continue
    for inter, out in zip(c["actual_interactions"], detail):
        if inter["node_name"] == "judge" and not out["test_pass"]:
            verdict = inter["messages"][0].replace("\n", " ")[:60]
            print(f"  {c['name']}: in-loop {verdict!r} -> {out['reason'][:160]!r}")
print("per case:")
for c, s, p, why, _ in rows:
    tag = "ERROR" if is_error(why) else ("pass" if p else "fail")
    print(f"  {c['name'][:52]:52s} {c['evaluator']:18s} {tag:5s} {s:.2f}")
