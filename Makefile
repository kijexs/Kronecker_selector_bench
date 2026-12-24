SHELL := /bin/bash
.DEFAULT_GOAL := all

DATA_DIR ?= kron_mat
GRAPHS ?= graphs.txt
RUN_DIR ?= results/$(shell date -u +%Y%m%dT%H%M%SZ)
# Freeze the run directory: every stage must refer to the same experiment.
RUN_DIR := $(RUN_DIR)
WARMUPS ?= 2
RUNS ?= 40
THREADS ?= 1
JOBS ?= 4
TIMEOUT ?= 3600
JIT_MODES ?= on off
PYTHON ?= python3
ANALYSIS_PYTHON ?= .venv/bin/python

.PHONY: all bench plot archive deps
all: deps
	@test ! -e "$(RUN_DIR)" || { echo "Run directory already exists: $(RUN_DIR)" >&2; exit 1; }
	@rc=0; $(MAKE) bench RUN_DIR="$(RUN_DIR)" || rc=1; \
	if [[ -f "$(RUN_DIR)/experiment.txt" ]]; then \
	  $(MAKE) plot RUN_DIR="$(RUN_DIR)" || rc=1; \
	  $(MAKE) archive RUN_DIR="$(RUN_DIR)" || rc=1; \
	fi; exit $$rc

bench:
	DATA_DIR="$(DATA_DIR)" GRAPHS="$(GRAPHS)" RUN_DIR="$(RUN_DIR)" \
	WARMUPS="$(WARMUPS)" RUNS="$(RUNS)" THREADS="$(THREADS)" JOBS="$(JOBS)" \
	TIMEOUT="$(TIMEOUT)" JIT_MODES="$(JIT_MODES)" PYTHON="$(PYTHON)" ./run_bench.sh

deps:
	@if [[ "$(ANALYSIS_PYTHON)" == .venv/bin/python ]]; then \
	  [[ -x .venv/bin/python ]] || $(PYTHON) -m venv .venv; \
	  .venv/bin/python -m pip install -r requirements.txt; \
	else "$(ANALYSIS_PYTHON)" -c 'import numpy, scipy, pandas, matplotlib'; fi

plot:
	"$(ANALYSIS_PYTHON)" scripts/analyze.py "$(RUN_DIR)"

archive:
	tar -czf "$(RUN_DIR).tar.gz" -C "$$(dirname "$(RUN_DIR)")" "$$(basename "$(RUN_DIR)")"
