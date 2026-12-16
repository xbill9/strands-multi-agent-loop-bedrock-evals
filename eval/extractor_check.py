"""Compare Strands Evals' extract_graph_interactions with the replies streamed during the same run.

    python3 eval/extractor_check.py

Needs infra/local.sh up stub. Runs "Curling" once with the real judge and once with the always-fail judge
(three rounds), and prints, per node execution, whether the extractor's message matches the streamed reply.
"""

import asyncio
import os
import sys

from strands_evals.extractors.graph_extractor import extract_graph_interactions

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "agents"))
from common import STUB_JUDGE_PORT  # noqa: E402
from orchestrator import run  # noqa: E402


async def check(label: str) -> None:
    _, result, stages = await run("Curling")
    native = extract_graph_interactions(result)
    ids = [id(n) for n in result.execution_order]
    print(
        f"{label}: {len(stages)} node runs, {len(native)} extracted, {len(set(ids))} distinct node objects in execution_order"
    )
    for i, ((node, _, text), ext) in enumerate(zip(stages, native), 1):
        same = "".join(ext["messages"]).strip() == text.strip()
        print(
            f"  {i} {node:16s} extracted={ext['node_name']:16s} same_message={same}  streamed={text.strip()[:40]!r}  extracted={''.join(ext['messages']).strip()[:40]!r}"
        )


os.environ.pop("JUDGE_URL", None)
asyncio.run(check("real judge"))
os.environ["JUDGE_URL"] = f"http://localhost:{STUB_JUDGE_PORT}/"
asyncio.run(check("always-fail judge"))
