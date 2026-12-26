SHELL := /bin/bash
.DEFAULT_GOAL := all

DATA_DIR ?= kron_mat
GRAPHS ?= graphs.txt
RUN_DIR ?= results/run_$(shell i=1; while test -e results/run_$$i; do i=$$((i+1)); done; echo $$i)
# Freeze the run directory: every stage must refer to the same experiment.
RUN_DIR := $(RUN_DIR)
WARMUPS ?= 2
RUNS ?= 40
THREADS ?= 0
JOBS ?= 4
JIT_MODES ?= on off
PYTHON ?= python3
ANALYSIS_PYTHON ?= .venv/bin/python

.PHONY: all bench plot deps
all: deps
	@test ! -e "$(RUN_DIR)" || { echo "Run directory already exists: $(RUN_DIR)" >&2; exit 1; }
	$(MAKE) bench RUN_DIR="$(RUN_DIR)"
	$(MAKE) plot RUN_DIR="$(RUN_DIR)"

bench:
	DATA_DIR="$(DATA_DIR)" GRAPHS="$(GRAPHS)" RUN_DIR="$(RUN_DIR)" \
	WARMUPS="$(WARMUPS)" RUNS="$(RUNS)" THREADS="$(THREADS)" JOBS="$(JOBS)" \
	JIT_MODES="$(JIT_MODES)" PYTHON="$(PYTHON)" ./run_bench.sh

deps:
	@if [[ "$(ANALYSIS_PYTHON)" == .venv/bin/python ]]; then \
	  [[ -x .venv/bin/python ]] || $(PYTHON) -m venv .venv; \
	  .venv/bin/python -m pip install -r requirements.txt; \
	else "$(ANALYSIS_PYTHON)" -c 'import numpy, pandas, matplotlib'; fi

plot:
	"$(ANALYSIS_PYTHON)" scripts/analyze.py "$(RUN_DIR)"
