# OpsPulse Golden Questions scoreboard. See scoreboard/run.py.
#   make scoreboard           full run (resumes), then report
#   make scoreboard-smoke     2 questions, 1 run, 1 model, both arms
#   make scoreboard-report    JSON + table from existing results, no model
#   make scoreboard-test      offline unit tests
#   make chapter-test         chapter test suites (skip what needs the platform)
#   make scoreboard-incidents TAG=...  Chapter 11 incident tasks (L3)
#   make gates TAG=...        write gates.yaml floors from a baseline report
#   make gate TAG=...         fail if a report falls below a floor
# Override on the command line, e.g.
#   make scoreboard MODELS="gemma4:12b gpt-oss:20b" BASE_URL=http://host/v1
#   make scoreboard ARMS=ch07 AGENT=pydantic   tools over MCP (Chapter 7)

PY        ?= .venv/bin/python
MODELS    ?= gemma4:12b
ARMS      ?= baseline semantic
RUNS      ?= 3
BASE_URL  ?= http://localhost:11434/v1
QUESTIONS ?= scoreboard/questions_v2.yaml
DATE      := $(shell date +%Y-%m-%d)
TAG       ?= $(DATE)
SMOKE_IDS ?= v01 v06
AGENT     ?= openai

export SB_BASE_URL := $(BASE_URL)

.PHONY: scoreboard scoreboard-smoke scoreboard-report scoreboard-test \
        chapter-test scoreboard-incidents gates gate

scoreboard:
	"$(PY)" -u -m scoreboard.run --models $(MODELS) --arms $(ARMS) \
	  --runs $(RUNS) --questions $(QUESTIONS) --tag $(TAG) \
	  --agent $(AGENT)
	$(MAKE) scoreboard-report TAG=$(TAG)

scoreboard-smoke:
	"$(PY)" -u -m scoreboard.run --models $(firstword $(MODELS)) \
	  --arms $(ARMS) --runs 1 --questions $(QUESTIONS) \
	  --only $(SMOKE_IDS) --tag smoke-$(DATE)
	$(MAKE) scoreboard-report TAG=smoke-$(DATE)

scoreboard-report:
	"$(PY)" -m scoreboard.report --questions $(QUESTIONS) \
	  --episodes scoreboard/results/episodes_$(TAG).jsonl

scoreboard-test:
	"$(PY)" -m unittest discover -s scoreboard/tests -t .

chapter-test:
	"$(PY)" -m pytest -q --import-mode=importlib $(wildcard ch*/tests)

scoreboard-incidents:
	"$(PY)" -u -m scoreboard.run_incidents --runs $(RUNS) --tag $(TAG) \
	  $(if $(ONLY),--only $(ONLY))
	"$(PY)" -m scoreboard.report_incidents --tag $(TAG)

gates:
	"$(PY)" -m scoreboard.gates make \
	  --report scoreboard/results/scoreboard_$(TAG).json

gate:
	"$(PY)" -m scoreboard.gates check \
	  --report scoreboard/results/scoreboard_$(TAG).json \
	  $(if $(ARM),--arm $(ARM)) $(foreach f,$(FROM),--from $(f))
