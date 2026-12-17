# The multi-agent-loop course creator on Strands Agents (Nova 2 Lite on Bedrock), scored with Strands Evals.

.PHONY: all help install local local-inproc down run run-inproc batch summary eval eval-summary test test-fail test-fail-a2a lint format clean aws-agents aws-status aws-run aws-test-fail aws-batch aws-eval aws-eval-summary aws-judge-fixtures aws-judge-fixtures-summary shallow-fixtures aws-judge-shallow judge-shallow-summary aws-destroy

TOPIC ?= Curling
PORT_BASE ?= 8300
export PORT_BASE
PIP := python3 -m pip install --user --break-system-packages
TOPICS := "Curling" "History of coffee" "Create a course about the history of the bicycle" "Photosynthesis" "The Roman Empire"

all: help

help:
	@echo "make install       packages into the active python3 (no venv)"
	@echo "make local         three A2A agents ($$(($(PORT_BASE)+1))-$$(($(PORT_BASE)+3))) and the web app; UI at http://localhost:$(PORT_BASE)"
	@echo "make local-inproc  the web app with the agents in its own process (no A2A)"
	@echo "make down          stop the agents and the web app"
	@echo "make run [TOPIC=]  one run in the terminal, over A2A (needs make local)"
	@echo "make run-inproc    one run in the terminal, agents in process"
	@echo "make batch         five topics twice each over A2A into results/batch.jsonl (needs make local)"
	@echo "make summary       counts for results/batch.jsonl"
	@echo "make eval          Strands Evals experiment over A2A: the batch topics twice + the always-fail judge, into results/eval-report.json"
	@echo "make eval-summary  counts for results/eval-report.json (EVAL_MODEL sets the LLM judge)"
	@echo "make test          offline tests"
	@echo "make test-fail     fail path: a judge that always fails; loop stops after 3 rounds (in process)"
	@echo "make test-fail-a2a the same over A2A, with the stand-in judge on $$(($(PORT_BASE)+12))"
	@echo "make aws-agents    deploy the agents to Bedrock AgentCore Runtime (code zip, A2A, IAM auth)"
	@echo "make aws-status    runtime names, status and ARNs"
	@echo "make aws-run [TOPIC=]  one run from here against the AgentCore agents, signed with SigV4"
	@echo "make aws-test-fail the fail path, against the always-fail judge on AgentCore"
	@echo "make aws-batch     the ten-run batch against AgentCore into results/aws-batch.jsonl"
	@echo "make aws-eval      the Strands Evals experiment against AgentCore into results/aws-eval-report.json"
	@echo "make aws-eval-summary  counts for results/aws-eval-report.json"
	@echo "make aws-judge-fixtures  the AgentCore judge on the ADK suite's labeled judge fixtures, 20 runs each"
	@echo "make aws-judge-fixtures-summary  its counts beside the Gemini judge's (ADK_EVALS=path to multi-agent-loop-evals)"
	@echo "make shallow-fixtures  rebuild eval/fixtures/judge_shallow*.evalset.json from the two reports"
	@echo "make aws-judge-shallow  the AgentCore judge on them, 20 runs each, in the ADK wording and the loop's wording"
	@echo "make judge-shallow-summary  both judges, both wordings (GEMINI_SHALLOW=, GEMINI_SHALLOW_LOOP= summary.json paths)"
	@echo "make aws-destroy   delete the runtimes"
	@echo "make lint | format | clean"
	@echo "Needs AWS credentials (aws login) with Bedrock access in us-east-1."

install:
	$(PIP) -r requirements.txt

local:
	infra/local.sh up

local-inproc:
	infra/local.sh up local

down:
	infra/local.sh down

run:
	cd agents && python3 orchestrator.py $(TOPIC)

run-inproc:
	cd agents && AGENTS=local python3 orchestrator.py $(TOPIC)

batch:
	python3 eval/run_batch.py results/batch.jsonl 2 $(TOPICS)

eval:
	infra/local.sh up stub
	python3 eval/experiment.py results/eval-report.json 2

eval-summary:
	python3 eval/eval_summary.py results/eval-report.json

summary:
	python3 eval/summary.py results/batch.jsonl

test:
	python3 -m unittest discover -s tests -v

test-fail:
	cd agents && AGENTS=local FAIL_JUDGE=1 python3 orchestrator.py $(TOPIC)

test-fail-a2a:
	infra/local.sh up stub
	cd agents && JUDGE_URL=http://localhost:$$(($(PORT_BASE)+12))/ python3 orchestrator.py $(TOPIC)

AWS_ARNS = $(shell python3 -c "import json; d = json.load(open('.run/agentcore.json')); print(' '.join(k.upper() + '_ARN=' + v for k, v in d.items() if k != 'fail_judge'))" 2>/dev/null)
FAIL_JUDGE_ARN = $(shell python3 -c "import json; print(json.load(open('.run/agentcore.json'))['fail_judge'])" 2>/dev/null)

aws-agents:
	python3 infra/agentcore.py deploy

aws-status:
	python3 infra/agentcore.py status

aws-run:
	cd agents && env $(AWS_ARNS) python3 orchestrator.py $(TOPIC)

aws-test-fail:
	cd agents && env $(AWS_ARNS) JUDGE_ARN=$(FAIL_JUDGE_ARN) python3 orchestrator.py $(TOPIC)

aws-batch:
	env $(AWS_ARNS) python3 eval/run_batch.py results/aws-batch.jsonl 2 $(TOPICS)

aws-eval:
	env $(AWS_ARNS) FAIL_JUDGE_ARN=$(FAIL_JUDGE_ARN) python3 eval/experiment.py results/aws-eval-report.json 2

aws-eval-summary:
	python3 eval/eval_summary.py results/aws-eval-report.json

FIXTURES := eval/fixtures/judge.evalset.json eval/fixtures/judge_coffee_ab.evalset.json
ADK_EVALS ?= ../multi-agent-loop-evals

aws-judge-fixtures:
	JUDGE_ARN=$(shell python3 -c "import json; print(json.load(open('.run/agentcore.json'))['judge'])" 2>/dev/null) python3 eval/judge_fixtures.py results/aws-judge-fixtures.jsonl 20 $(FIXTURES)

aws-judge-fixtures-summary:
	python3 eval/judge_fixtures_summary.py results/aws-judge-fixtures.jsonl $(ADK_EVALS)/results/20261214T014624Z/summary.json $(ADK_EVALS)/results/20261214T015728Z/summary.json

JUDGE_ARN_ONLY = $(shell python3 -c "import json; print(json.load(open('.run/agentcore.json'))['judge'])" 2>/dev/null)
GEMINI_SHALLOW ?= $(abspath $(ADK_EVALS))/results/20261217T011748Z/summary.json
GEMINI_SHALLOW_LOOP ?= $(abspath $(ADK_EVALS))/results/20261217T013032Z/summary.json

shallow-fixtures:
	python3 eval/make_shallow_fixtures.py eval/fixtures/judge_shallow.evalset.json results/eval-report.json results/aws-eval-report.json

aws-judge-shallow:
	JUDGE_ARN=$(JUDGE_ARN_ONLY) python3 eval/judge_fixtures.py results/aws-judge-shallow.jsonl 20 eval/fixtures/judge_shallow.evalset.json
	FORMAT=loop JUDGE_ARN=$(JUDGE_ARN_ONLY) python3 eval/judge_fixtures.py results/aws-judge-shallow-loopformat.jsonl 20 eval/fixtures/judge_shallow.evalset.json

judge-shallow-summary:
	cd eval && python3 shallow_summary.py ../results/aws-judge-shallow.jsonl ../results/aws-judge-shallow-loopformat.jsonl $(GEMINI_SHALLOW) $(GEMINI_SHALLOW_LOOP)

aws-destroy:
	python3 infra/agentcore.py destroy

lint:
	ruff check agents app eval tests infra
	ruff format --check agents app eval tests infra
	bash -n infra/local.sh

format:
	ruff format agents app eval tests infra

clean:
	rm -rf .run agents/__pycache__ app/__pycache__ tests/__pycache__ eval/__pycache__ .ruff_cache
