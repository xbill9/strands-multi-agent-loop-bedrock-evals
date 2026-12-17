"""Counts for eval/judge_fixtures.py output, beside the Gemini judge's counts from the ADK suite.

    python3 eval/judge_fixtures_summary.py NOVA.jsonl [ADK_SUMMARY.json ...]

ADK_SUMMARY.json is a multi-agent-loop-evals results/<run>/summary.json; its judge entries give the
Gemini judge's passed runs per case (passed = verdict matched the label).
"""

import json
import sys
from collections import defaultdict
from math import sqrt


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def fmt(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k:3d} of {n:3d}  ({lo:.0%} to {hi:.0%})"


def main() -> None:
    recs = [json.loads(line) for line in open(sys.argv[1])]
    gemini = {}
    for path in sys.argv[2:]:
        for agent in json.load(open(path)):
            for c in agent["per_case"]:
                gemini.setdefault(c["eval_id"], (c["passed"], c["runs"]))

    by_case = defaultdict(list)
    for r in recs:
        by_case[(r["eval_id"], r["label"])].append(r)

    print(f"calls: {len(recs)}, errors: {sum(r['verdict'] == 'error' for r in recs)}")
    print(
        f"{'case':36s} {'label':5s}  {'Nova 2 Lite: matches label':28s}  Gemini 3 Flash: matches label"
    )
    tot = defaultdict(lambda: [0, 0, 0, 0])
    for (eid, label), rs in sorted(by_case.items(), key=lambda x: (x[0][1], x[0][0])):
        k = sum(r["verdict"] == label for r in rs)
        g = gemini.get(eid)
        t = tot[label]
        t[0] += k
        t[1] += len(rs)
        if g:
            t[2] += g[0]
            t[3] += g[1]
        gs = fmt(*g) if g else "-"
        print(f"{eid:36s} {label:5s}  {fmt(k, len(rs)):28s}  {gs}")
    for label, (k, n, gk, gn) in sorted(tot.items()):
        print(
            f"{'all ' + label + '-labeled':36s} {label:5s}  {fmt(k, n):28s}  {fmt(gk, gn) if gn else '-'}"
        )


if __name__ == "__main__":
    main()
