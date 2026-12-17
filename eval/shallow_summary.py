"""The shallow-research fixtures: how often each judge said pass, per case, beside the evaluator's label.

    python3 eval/shallow_summary.py NOVA_ADK.jsonl NOVA_LOOP.jsonl GEMINI_ADK_SUMMARY.json GEMINI_LOOP_SUMMARY.json

NOVA_ADK.jsonl / NOVA_LOOP.jsonl: eval/judge_fixtures.py output with FORMAT=adk and FORMAT=loop.
GEMINI_*_SUMMARY.json: multi-agent-loop-evals results/<run>/summary.json for the judge_shallow and
judge_shallow_loop suites,
where "passed" means the Gemini judge's verdict matched the label; judged pass is derived from that.
Counts, intervals and agreement are computed here.
"""

import json
import sys
from collections import defaultdict

from judge_fixtures_summary import wilson


def nova(path: str) -> tuple[dict, dict, int]:
    passes, runs, errors = defaultdict(int), defaultdict(int), 0
    labels = {}
    for line in open(path):
        r = json.loads(line)
        runs[r["eval_id"]] += 1
        passes[r["eval_id"]] += r["verdict"] == "pass"
        errors += r["verdict"] == "error"
        labels[r["eval_id"]] = r["label"]
    return {k: (passes[k], runs[k]) for k in runs}, labels, errors


def gemini(path: str, labels: dict) -> tuple[dict, int]:
    out, errors = {}, 0
    for agent in json.load(open(path)):
        errors += agent["case_runs_errored"]
        for c in agent["per_case"]:
            k = c["eval_id"]
            judged_pass = (
                c["passed"] if labels[k] == "pass" else c["runs"] - c["passed"]
            )
            out[k] = (judged_pass, c["runs"])
    return out, errors


def cell(kn) -> str:
    k, n = kn
    return f"{k:2d}/{n}"


def ci(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k:3d} of {n:3d} ({lo:.0%} to {hi:.0%})"


adk, labels, e1 = nova(sys.argv[1])
loop, _, e2 = nova(sys.argv[2])
gem, e3 = gemini(sys.argv[3], labels)
gem_loop, e4 = gemini(sys.argv[4], labels)
cols = {
    "Nova, ADK wording": adk,
    "Nova, loop wording": loop,
    "Gemini, ADK wording": gem,
    "Gemini, loop wording": gem_loop,
}
print(f"errors: Nova {e1} + {e2}, Gemini {e3} + {e4}")
print(
    "Times judged pass out of runs, per case. Label = the verdict Claude Sonnet 4.6 would give."
)
print(f"{'case':36s} {'label':5s}  " + "  ".join(f"{c:>20s}" for c in cols))
order = sorted(labels, key=lambda k: (labels[k], k))
for k in order:
    print(
        f"{k:36s} {labels[k]:5s}  "
        + "  ".join(f"{cell(d[k]):>20s}" for d in cols.values())
    )

print("\nJudged pass, all runs, by label:")
for label in ("pass", "fail"):
    ids = [k for k in order if labels[k] == label]
    print(f"  labeled {label} ({len(ids)} cases)")
    for name, d in cols.items():
        k = sum(d[i][0] for i in ids)
        n = sum(d[i][1] for i in ids)
        print(f"    {name:20s} {ci(k, n)}")

print("\nMajority verdict per case (pass if judged pass in more than half the runs):")
for name, d in cols.items():
    maj = {i: "pass" if d[i][0] * 2 > d[i][1] else "fail" for i in order}
    agree = sum(maj[i] == labels[i] for i in order)
    fails = sum(maj[i] == "fail" for i in order)
    print(
        f"  {name:20s} fails {fails:2d} of {len(order)} cases, agrees with the label on {agree} of {len(order)}"
    )

print("\nCases where each judge gave the same verdict in all runs:")
for name, d in cols.items():
    steady = sum(d[i][0] in (0, d[i][1]) for i in order)
    print(f"  {name:20s} {steady} of {len(order)}")
