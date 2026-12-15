# Homework 10, Zunaira Arif: one-command reproduction of the key result.
#
#   make reproduce  the one documented reproduction command: the key result, the |t|-slope fits
#                   and the paper figure (results/results_fig1_arif.pdf)
#   make result     figure + table in results/, JSON log in logs/   (no API key, no network needed)
#   make check      run the result twice and check the outputs are identical
#   make agent      ask Claude again (needs ANTHROPIC_API_KEY in .env); then run "make result"
#   make pipeline   only the data pipeline (writes provenance_arif.json and a JSON log)
#
# PYTHONHASHSEED is fixed so that Python's string hashing is the same in every run.

PYTHON ?= python3
export PYTHONHASHSEED = 0

.PHONY: reproduce result slopes figures check agent pipeline

reproduce: result slopes figures

result:
	$(PYTHON) run_result_arif.py

slopes:
	$(PYTHON) fit_slopes_arif.py

figures: result
	$(PYTHON) make_results_fig1_arif.py

check:
	$(PYTHON) check_reproducible_arif.py

agent:
	$(PYTHON) run_result_arif.py --agent live

pipeline:
	$(PYTHON) data_pipeline_arif.py
