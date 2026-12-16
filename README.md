# Strands multi-agent loop on Bedrock, scored with Strands Evals

[strands-multi-agent-loop-bedrock](https://github.com/xbill9/strands-multi-agent-loop-bedrock) (researcher, judge, content builder on Strands Agents, Nova 2 Lite on Bedrock, over A2A) scored with [Strands Evals](https://github.com/strands-agents/evals) (`strands-agents-evals` 1.13.2). The loop's code is the Bedrock sibling's; this repo adds `eval/experiment.py`.

The question it answers: in the Bedrock sibling's ten runs the in-loop judge (Nova 2 Lite) passed the research on round 1 every time. Is that judge right?

## Run it

```
make install          # packages into python3 (no venv)
aws login             # Bedrock access in us-east-1
make eval             # starts the agents (:8301-8303) and the always-fail judge (:8312), runs the experiment
make eval-summary     # counts from results/eval-report.json
make test             # offline tests, including the deterministic evaluator
make down
```

`EVAL_MODEL` sets the LLM judge (default `global.anthropic.claude-sonnet-4-6`, the Strands Evals default). `make local`, `make run`, `make batch` and the rest work as in the Bedrock sibling.

## The experiment

One Strands Evals `Experiment`; the task runs the loop over A2A and returns the course, the node trajectory with each verdict, and one interaction per node run.

- **Cases:** the five batch topics twice each, plus "Curling" against the always-fail judge, where the course checks should fail.
- **`course_h1`:** `StartsWith("# ")`, the content builder's first formatting rule.
- **`loop_shape`:** a custom deterministic `Evaluator`: researcher and judge alternate for at most three rounds, and the builder runs once, last, exactly when the last verdict is pass.
- **`course_quality`:** `OutputEvaluator`, a rubric made from the content builder's own instructions plus "no false claims".
- **`loop_interactions`:** `InteractionsEvaluator` with one rubric per node. The judge node's rubric asks the evaluator to decide what a strict editor should conclude and to pass the in-loop judge only if it agrees.

The loop runs on Nova 2 Lite and the evaluator on Claude Sonnet 4.6, so no model grades its own work.

## Results

One run of the experiment, 11 cases, 396.8 s in all (`results/eval-report.json`, counts from `eval/eval_summary.py` in `docs/evidence/eval-summary.txt`):

- 🟢 `loop_shape` passed 10 of 10 loop runs and the always-fail case: every run followed the loop's rules.
- ⚠️ `course_h1` passed 9 of 10: one bicycle course opened with `### Course: The History of the Bicycle` and used `####` for its sections.
- ⚠️ `course_quality` passed 8 of 10 (mean score 0.928). The same bicycle course scored 0.5: its headings, plus names and titles the evaluator judged invented (a "Douglas Grasso", a misattributed Herlihy book title, a documentary it could not find). A Roman Empire course scored 0.833 for placing "By 100 BC ... control most of the Mediterranean basin" in its section on the Empire, which began in 27 BC. These are the evaluator's judgments, unchecked.
- ❌ **The evaluator disagreed with the in-loop judge in 3 of 10 runs** (Photosynthesis #1, bicycle #2, Roman Empire #2). Each time Nova 2 Lite passed the research and Sonnet 4.6 said a strict editor would fail it as too shallow for a full course. Nova failed no research in these ten runs.
- 🟢 On the always-fail case the evaluator agreed with all three "fail" verdicts, and failed two of the three research rounds for factual errors about curling.
- 🟢 Researcher interactions passed 9 of 10 and content builder interactions 9 of 10 in the loop runs.

The Bedrock sibling's batch, where every run passed on round 1, measured how often the loop's judge says pass. This experiment adds a second opinion: in 3 of 10 runs the loop should have gone round again.

## Strands Evals findings

- **An evaluator error scores as a fail.** With `EVAL_MODEL=global.anthropic.claude-sonnet-5-5`, which this session could not call (`AccessDeniedException`, AWS Marketplace), both LLM evaluators returned score 0.0, `test_pass` False, reason `Evaluator error: ...` (`docs/evidence/evaluator-error-row.txt`). `eval/eval_summary.py` counts rows whose reason starts with `Evaluator error` as errors, apart from fails.
- **`extract_graph_interactions` repeats the last round on a looping graph.** It walks `GraphResult.execution_order`, which holds the same node object for each run of a node. On a one-round run it matched the streamed replies 3 of 3; on the three-round always-fail run, every researcher row carried the last round's research (`eval/extractor_check.py`, `docs/evidence/extractor-check.txt`). The experiment builds its interactions from the graph's stream events instead.
- An async task works with `run_evaluations_async(task, max_workers=1)`; `run_evaluations` refuses an async task.

Scope: one run of 11 cases, one loop model, one evaluator model, default sampling, Strands 1.70.0, strands-agents-evals 1.13.2, a2a-sdk 0.3.26 (`results/host.txt`). An LLM evaluator gives a second opinion; its reason for every row is in the report.

## Ports

`:8300` web app, `:8301`-`:8303` agents, `:8312` always-fail judge (`PORT_BASE` moves them).
