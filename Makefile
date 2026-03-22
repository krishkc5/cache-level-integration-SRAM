ifeq ($(wildcard .venv/bin/python),.venv/bin/python)
PYTHON := .venv/bin/python
else
PYTHON ?= python3
endif

PYTEST ?= $(PYTHON) -m pytest

.PHONY: config test basic metrics workloads sweep plots regen-all clean

config:
	$(PYTHON) scripts/generate_sv_config.py

basic: config
	$(PYTEST) -q tests/test_basic_functionality.py

metrics: config
	$(PYTEST) -q tests/test_cache_metrics.py

workloads: config
	$(PYTEST) -q tests/test_workloads.py

test: config
	$(PYTEST) -q tests/test_basic_functionality.py tests/test_cache_metrics.py tests/test_workloads.py

sweep: config
	$(PYTHON) scripts/run_sweeps.py

plots:
	mkdir -p results/plots
	$(PYTHON) scripts/generate_plots.py

regen-all: config test sweep plots

clean:
	rm -rf sim_build .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
