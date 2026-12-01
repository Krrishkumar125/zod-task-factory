PY ?= python3

.PHONY: setup test manifest prepare mine build harbor mutate vary report all judge lint

setup:            ## install the pipeline and Harbor into .venv
	$(PY) -m venv .venv && .venv/bin/pip install -q -e ".[dev,harbor]"

test:             ## unit tests for the pipeline itself
	$(PY) -m pytest -q

manifest:         ## shipped packages match tasks/MANIFEST.json
	$(PY) scripts/check_manifest.py

prepare:          ## clone zod, pin the base commit, install, baseline run
	$(PY) -m taskfactory prepare

mine:
	$(PY) -m taskfactory mine

build:            ## novelty probe + native validation + package assembly
	$(PY) -m taskfactory build

harbor:           ## official nop / oracle matrix in Docker for every task
	$(PY) -m taskfactory harbor

mutate:
	$(PY) -m taskfactory mutate

vary:
	$(PY) -m taskfactory vary

report:
	$(PY) -m taskfactory report

all:              ## every stage, from a clean clone to the summary
	$(PY) -m taskfactory all

judge:            ## only the validation matrix on the shipped packages, exactly as in the guide
	@for t in tasks/*/; do \
	  echo "== $$t"; \
	  harbor run -p $$t -a nop -k 1 -o jobs/$$(basename $$t)/nop --no-delete -y; \
	  harbor run -p $$t -a oracle -k 1 -o jobs/$$(basename $$t)/oracle --no-delete -y; \
	done; \
	$(PY) scripts/rewards.py jobs

lint:             ## Harbor's static checks on every package
	@for t in tasks/*/; do harbor lint --ignore shared-verifier $$t || exit 1; done
