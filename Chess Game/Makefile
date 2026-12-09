PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: test test_all test_bst test_explorer run benchmark

test: test_all

test_all: test_bst test_explorer

test_bst:
	$(PYTHON) -m unittest -v bst_test

test_explorer:
	$(PYTHON) -m unittest discover -v

run:
	$(PYTHON) explorer.py

benchmark:
	$(PYTHON) benchmark.py
