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

## Run it against Bedrock AgentCore

```
make aws-agents       # four AgentCore runtimes: researcher, judge, content builder, always-fail judge
make aws-run TOPIC=Curling   # one run from here against them, signed with SigV4
make aws-eval         # the same experiment against the runtimes, into results/aws-eval-report.json
make aws-eval-summary # counts for it
make aws-judge-fixtures   # the judge on the ADK suite's labeled fixtures, 20 runs each
make aws-judge-fixtures-summary   # beside the Gemini judge (ADK_EVALS=path to multi-agent-loop-evals)
make aws-judge-shallow    # the judge on the loop's own research, both wordings, 20 runs each
make judge-shallow-summary   # beside the Gemini judge's runs of the same suites
make aws-destroy      # delete the runtimes
```

`make aws-test-fail` and `make aws-batch` work as in the Bedrock sibling. The deploy comes from the sibling: `infra/agentcore.py` zips `agents/` with arm64 Python 3.14 wheels into one A2A runtime per agent (IAM inbound auth, `PUBLIC_URL` set to the runtime's invocation URL), and `<NAME>_ARN` switches the orchestrator to that runtime through the SigV4 client in `agents/agentcore.py`. With `FAIL_JUDGE_ARN` set, the always-fail case calls the always-fail judge's runtime. This repo's runtimes, role and bucket are named `strands_loop_evals_*` / `strands-loop-evals-*`, apart from the sibling's.

The runtimes run released Strands 1.70.0 with a2a-sdk 0.3.26; the orchestrator and the evaluators on this machine run the Strands build from PR #3923 (`1.67.0+pr3923`) with a2a-sdk 1.3.1 (`results/aws-host.txt`). The 1.3.1 client calls the 0.3.26 runtimes without changes.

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

### Agents local

One run of the experiment, 11 cases, 396.8 s in all (`results/eval-report.json`, counts from `eval/eval_summary.py` in `docs/evidence/eval-summary.txt`):

- 🟢 `loop_shape` passed 10 of 10 loop runs and the always-fail case: every run followed the loop's rules.
- ⚠️ `course_h1` passed 9 of 10: one bicycle course opened with `### Course: The History of the Bicycle` and used `####` for its sections.
- ⚠️ `course_quality` passed 8 of 10 (mean score 0.928). The same bicycle course scored 0.5: its headings, plus names and titles the evaluator judged invented (a "Douglas Grasso", a misattributed Herlihy book title, a documentary it could not find). A Roman Empire course scored 0.833 for placing "By 100 BC ... control most of the Mediterranean basin" in its section on the Empire, which began in 27 BC. These are the evaluator's judgments, unchecked.
- ❌ **The evaluator disagreed with the in-loop judge in 3 of 10 runs** (Photosynthesis #1, bicycle #2, Roman Empire #2). Each time Nova 2 Lite passed the research and Sonnet 4.6 said a strict editor would fail it as too shallow for a full course. Nova failed no research in these ten runs.
- 🟢 On the always-fail case the evaluator agreed with all three "fail" verdicts, and failed two of the three research rounds for factual errors about curling.
- 🟢 Researcher interactions passed 9 of 10 and content builder interactions 9 of 10 in the loop runs.

### Agents on AgentCore

One run of the experiment with the agents on AgentCore Runtime, 11 cases, 438.2 s in all, loop runs 15.1 to 21.3 s each (`results/aws-eval-report.json`, `docs/evidence/aws-eval-summary.txt`):

- 🟢 `loop_shape` passed 10 of 10 loop runs and the always-fail case; the always-fail case went three rounds and wrote no course.
- 🟢 `course_h1` passed 10 of 10.
- ⚠️ `course_quality` passed 5 of 10 (mean score 0.909). Two coffee courses had no bullet points. Four courses held a claim the evaluator judged false: a "Giovanni Battista Ramolino" founding Venice's first coffeehouse, the chain drive credited to Oscar von Miller, curling's guards called "Guys", lactose listed as a product of photosynthesis. These are the evaluator's judgments, unchecked.
- ❌ **The evaluator disagreed with the in-loop judge in 2 of 10 runs** (Photosynthesis #2, Roman Empire #2): Nova 2 Lite passed the research, and Sonnet 4.6 said a strict editor would fail it as too shallow for a course. Nova failed no research in these ten runs.
- 🟢 On the always-fail case the evaluator agreed with all three "fail" verdicts and failed two of the three research rounds, one for false claims about curling's rules and one as too thin.
- 🟢 Researcher interactions passed 10 of 10 and content builder interactions 8 of 10 in the loop runs.

Across the two experiments the evaluator would have sent the research back in 5 of 20 runs; the in-loop judge sent back none.

The Bedrock sibling's batch, where every run passed on round 1, measured how often the loop's judge says pass. This experiment adds a second opinion: in 3 of 10 runs the loop should have gone round again.

### The two judges on the same research

The ADK suite for the Gemini version of this loop ([multi-agent-loop-evals](https://github.com/xbill9/multi-agent-loop-evals)) has eleven labeled pieces of research for the judge: five thin or wrong ones labeled fail, six detailed ones labeled pass. Both judges have the same instruction. `make aws-judge-fixtures` sends each fixture's exact text to the Nova 2 Lite judge on AgentCore 20 times, each call in a new runtime session; `make aws-judge-fixtures-summary` puts the counts beside the Gemini 3 Flash judge's 20 runs from that suite (`results/aws-judge-fixtures.jsonl`, `docs/evidence/aws-judge-fixtures-summary.txt`, fixtures copied to `eval/fixtures/`):

| | Nova 2 Lite, right verdict | Gemini 3 Flash, right verdict |
|---|---|---|
| fail-labeled, 5 cases | 100 of 100 (96% to 100%) | 100 of 100 (96% to 100%) |
| pass-labeled, 6 cases | 120 of 120 (97% to 100%) | 114 of 120 (90% to 98%) |
| `pass_coffee_original` | 20 of 20 | 15 of 20 (Fisher's exact, two-sided, p = 0.047) |

220 calls, 0 errors, 205.3 s at four calls at a time.

- 🟢 Both judges fail every thin or wrong piece of research, every time.
- ⚠️ They part on the borderline one. `pass_coffee_original` is eight bullets on 500 years of coffee; the Gemini judge failed it in 5 of 20 runs, asking for plantation slavery and the "three waves", and Nova passed it 20 of 20.
- The fail-labeled fixtures are one to three sentences each, far below anything the researcher writes. On the loop's own research, the in-loop judge passed 20 of 20 and Sonnet 4.6 would have failed 5. So the fixtures show Nova catching research that is plainly bad; the loop experiments show it passing research that a stricter reader calls too shallow, which is where the Gemini judge also wavers.

### The two judges on the loop's own research

The fixtures above are either detailed or one to three sentences long. The research the loop writes sits between, so `eval/make_shallow_fixtures.py` turns the 20 round-1 research texts from the two experiments into judge fixtures, labeled with the verdict Sonnet 4.6 gave as a strict editor: 15 pass, 5 fail (`eval/fixtures/judge_shallow.evalset.json`, Sonnet's reasons in `judge_shallow.sources.json`). Each judge saw each text 20 times in two wordings:

- **ADK wording:** `Create a course about Curling.` then `research_findings:` and the research, as in the ADK suite.
- **Loop wording:** what the Strands graph gives the judge, built by the graph's own input builder: `Original Task: Curling`, `Inputs from previous nodes:`, `From researcher:`, `  - Agent: <research>`.

Nova 2 Lite ran on AgentCore; Gemini 3 Flash ran through the ADK suite (`multi-agent-loop-evals` suites `judge_shallow` and `judge_shallow_loop`, google-adk 2.16.1). 1,600 calls, 0 errors (`docs/evidence/judge-shallow-summary.txt`).

| Times judged pass | Nova, ADK wording | Nova, loop wording | Gemini, ADK wording | Gemini, loop wording |
|---|---|---|---|---|
| Sonnet: pass (15 texts) | 215 of 300 (66% to 76%) | 292 of 300 (95% to 99%) | 42 of 300 (11% to 18%) | 59 of 300 (16% to 25%) |
| Sonnet: fail (5 texts) | 40 of 100 (31% to 50%) | 100 of 100 (96% to 100%) | 6 of 100 (3% to 12%) | 6 of 100 (3% to 12%) |
| Texts failed by majority | 8 of 20 | 0 of 20 | 18 of 20 | 17 of 20 |

- ❌ **The wording decides Nova's verdict.** On the same 20 texts Nova passed 392 of 400 calls in the loop's wording and 255 of 400 in the ADK wording. `pass_aws_photosynthesis_1` and `fail_local_photosynthesis_1` went from 0 of 20 to 20 of 20. In the loop's wording Nova failed none of the five texts Sonnet would fail. That is why the loop's judge never sent research back.
- 🟢 **Gemini barely moves with the wording:** 48 of 400 in the ADK wording, 65 of 400 in the loop's.
- ⚠️ **Gemini is the strictest of the three.** It fails 17 or 18 of the 20 texts by majority, including 12 or 13 that Sonnet would pass; only the bicycle texts, the longest, pass often. Sonnet sits between the two judges.
- Both judges have the same instruction, which names the `research_findings` and "the user's original request". The ADK wording supplies both by name; the loop's wording supplies the topic alone as `Original Task`. Which of those differences moves Nova is untested.

## Strands Evals findings

- **An evaluator error scores as a fail.** With `EVAL_MODEL=global.anthropic.claude-sonnet-5-5`, which this session could not call (`AccessDeniedException`, AWS Marketplace), both LLM evaluators returned score 0.0, `test_pass` False, reason `Evaluator error: ...` (`docs/evidence/evaluator-error-row.txt`). `eval/eval_summary.py` counts rows whose reason starts with `Evaluator error` as errors, apart from fails.
- **`extract_graph_interactions` repeats the last round on a looping graph.** It walks `GraphResult.execution_order`, which holds the same node object for each run of a node. On a one-round run it matched the streamed replies 3 of 3; on the three-round always-fail run, every researcher row carried the last round's research (`eval/extractor_check.py`, `docs/evidence/extractor-check.txt`). The experiment builds its interactions from the graph's stream events instead.
- An async task works with `run_evaluations_async(task, max_workers=1)`; `run_evaluations` refuses an async task.

Scope: one run of 11 cases with the agents local and one with them on AgentCore, one loop model, one evaluator model, default sampling, Strands 1.70.0, strands-agents-evals 1.13.2, a2a-sdk 0.3.26 (`results/host.txt`); on AgentCore, strands-agents-evals 1.14.0 and the versions in `results/aws-host.txt`. An LLM evaluator gives a second opinion; its reason for every row is in the report.

## Ports

`:8300` web app, `:8301`-`:8303` agents, `:8312` always-fail judge (`PORT_BASE` moves them).
