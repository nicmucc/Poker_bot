# python3 on macOS/Linux, python on Windows (where python3 is often a Store stub)
PY ?= $(shell python3 -c '' >/dev/null 2>&1 && echo python3 || echo python)
CH ?= apex:think=0.01
CP ?= champion:v0:think=0.01
TAG ?=
NOTE ?=

.PHONY: test test-all quick gauntlet gauntlet6 compare freeze champions tables bundle clean

test:            ## fast test suite (must be green before every commit)
	$(PY) -m pytest

test-all:        ## everything incl. slow exhaustive evaluator check
	$(PY) -m pytest -m "slow or not slow"

quick:           ## 300-hand smoke gauntlet (crash/regression check)
	$(PY) -m harness.gauntlet --hero "apex:think=0.01" --quick

gauntlet:        ## 1000 duplicate hands per zoo opponent, heads-up
	$(PY) -m harness.gauntlet --hero "apex:think=0.01" --hands 1000

gauntlet6:       ## 6-max tables with random zoo opponents
	$(PY) -m harness.gauntlet --hero "apex:think=0.01" --players 6 --tables 8 --chunk 200 --config configs/6max_nlhe.json

compare:         ## champion/challenger gate: make compare CH="apex:think=0.01,x=1" CP="champion:v0:think=0.01"
	$(PY) -m harness.compare --challenger "$(CH)" --champion "$(CP)"

freeze:          ## snapshot current bot: make freeze TAG=v1 NOTE="what changed"
	@test -n "$(TAG)" || (echo "usage: make freeze TAG=v1 NOTE=..." && exit 1)
	$(PY) -m harness.champion freeze $(TAG) --note "$(NOTE)"

champions:
	$(PY) -m harness.champion list

tables:          ## rebuild data/ tables (~3 min) and push/fold charts (~2 min)
	$(PY) scripts/build_tables.py && $(PY) -m pokerbot.solver.pushfold

bundle:          ## single-file build -> dist/bot_single.py
	$(PY) scripts/bundle_single_file.py

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
