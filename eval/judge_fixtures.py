"""The Nova 2 Lite judge on the ADK suite's labeled fixtures: the same text the Gemini judge was given.

    python3 eval/judge_fixtures.py OUT.jsonl RUNS EVALSET.json [EVALSET.json ...]

Each eval case's user text (the request plus its research_findings) goes to the judge as one message,
RUNS times, each call in a fresh A2A client and, on AgentCore, a fresh runtime session. The label is
the status in the case's expected final response. One JSON line per call; counts and 95% Wilson
intervals are printed by eval/judge_fixtures_summary.py.

JUDGE_ARN set: the judge on AgentCore Runtime. Otherwise JUDGE_URL, default the local judge.
CONCURRENCY (default 4) calls in flight at once.
"""

import asyncio
import json
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agents"))
from orchestrator import read_verdict, remote  # noqa: E402

CONCURRENCY = int(os.environ.get("CONCURRENCY", "4"))


def fixtures(path: str) -> list[dict]:
    out = []
    for c in json.load(open(path))["eval_cases"]:
        turn = c["conversation"][0]
        text = turn["user_content"]["parts"][0]["text"]
        label = read_verdict(turn["final_response"]["parts"][0]["text"])
        out.append(
            {
                "evalset": os.path.basename(path),
                "eval_id": c["eval_id"],
                "label": label,
                "text": text,
            }
        )
    return out


async def call(fx: dict, run: int, sem: asyncio.Semaphore) -> dict:
    async with sem:
        t0 = time.time()
        reply = str(await remote("judge").invoke_async(fx["text"])).strip()
        return {
            "evalset": fx["evalset"],
            "eval_id": fx["eval_id"],
            "run": run,
            "label": fx["label"],
            "verdict": read_verdict(reply),
            "seconds": round(time.time() - t0, 1),
            "reply": reply,
        }


async def main(out: str, runs: int, paths: list[str]) -> None:
    seen, todo = set(), []
    for p in paths:
        for fx in fixtures(p):
            if fx["text"] in seen:  # pass_coffee_complete is pass_coffee
                continue
            seen.add(fx["text"])
            todo += [(fx, r) for r in range(runs)]
    where = os.environ.get("JUDGE_ARN") or os.environ.get("JUDGE_URL") or "local"
    print(f"{len(todo)} calls, judge {where}", flush=True)
    sem = asyncio.Semaphore(CONCURRENCY)
    t0 = time.time()
    with open(out, "w") as f:
        for coro in asyncio.as_completed([call(fx, r, sem) for fx, r in todo]):
            rec = await coro
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(
                rec["eval_id"],
                rec["run"],
                rec["label"],
                rec["verdict"],
                rec["seconds"],
                flush=True,
            )
    print(f"wrote {out} in {time.time() - t0:.1f} s")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]), sys.argv[3:]))
