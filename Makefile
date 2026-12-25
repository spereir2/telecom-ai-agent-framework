.PHONY: help install up down doctor smoke ingest eval eval-qa lint fmt typecheck test ci clean

OLLAMA_HOST ?= http://localhost:11434
OLLAMA_MODEL ?= qwen2.5:7b

help:
	@echo "Targets:"
	@echo "  install    - install dev dependencies (pip)"
	@echo "  up         - ensure native ollama is running and pull $(OLLAMA_MODEL)"
	@echo "  down       - stop native ollama service/process"
	@echo "  doctor     - verify local ollama connectivity, models, and RAG index"
	@echo "  smoke      - run nl-order against canonical example"
	@echo "  ingest     - rebuild the RAG knowledge-base index from corpus/"
	@echo "  eval       - run eval harness against current OLLAMA_MODEL=$(OLLAMA_MODEL)"
	@echo "  eval-qa    - run M2 Q&A eval harness against current OLLAMA_MODEL=$(OLLAMA_MODEL)"
	@echo "  lint       - ruff check"
	@echo "  fmt        - ruff format"
	@echo "  typecheck  - mypy"
	@echo "  test       - pytest"
	@echo "  ci         - lint + typecheck + test"

install:
	pip install -e ".[dev]"
	pre-commit install

up:
	@command -v ollama >/dev/null 2>&1 || { \
		echo "Error: 'ollama' not found in PATH."; \
		echo "  macOS:        brew install ollama"; \
		echo "  Ubuntu Linux: curl -fsSL https://ollama.com/install.sh | sh"; \
		exit 1; \
	}
	@if ! curl -sf "$(OLLAMA_HOST)/api/tags" >/dev/null 2>&1; then \
		echo "Starting native Ollama..."; \
		if [ "$$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1 && brew list --formula ollama >/dev/null 2>&1; then \
			brew services start ollama; \
		elif command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then \
			(systemctl start ollama 2>/dev/null || sudo -n systemctl start ollama 2>/dev/null || nohup ollama serve >/tmp/ollama.log 2>&1 &); \
		else \
			nohup ollama serve >/tmp/ollama.log 2>&1 & \
		fi; \
		for i in $$(seq 1 15); do \
			curl -sf "$(OLLAMA_HOST)/api/tags" >/dev/null 2>&1 && break; \
			sleep 1; \
		done; \
		curl -sf "$(OLLAMA_HOST)/api/tags" >/dev/null 2>&1 || { \
			echo "Error: Ollama did not become ready at $(OLLAMA_HOST). Check logs (/tmp/ollama.log or journalctl -u ollama)."; \
			exit 1; \
		}; \
	fi
	@echo "Ensuring model $(OLLAMA_MODEL) is pulled..."
	OLLAMA_HOST="$(OLLAMA_HOST)" ollama pull "$(OLLAMA_MODEL)"

down:
	@if [ "$$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1 && brew list --formula ollama >/dev/null 2>&1; then \
		brew services stop ollama || true; \
	elif command -v systemctl >/dev/null 2>&1 && systemctl is-active --quiet ollama 2>/dev/null; then \
		systemctl stop ollama 2>/dev/null || sudo -n systemctl stop ollama 2>/dev/null || true; \
	fi
	@pkill -f "ollama serve" 2>/dev/null || true

doctor:
	@echo "OS:          $$(uname -s) $$(uname -m)"
	@echo "Ollama CLI:  $$(ollama --version 2>/dev/null || echo 'not installed')"
	@echo "Ollama host: $(OLLAMA_HOST)"
	@curl -sf "$(OLLAMA_HOST)/api/tags" >/dev/null 2>&1 && echo "Ollama API:  reachable" || echo "Ollama API:  NOT reachable (run 'make up')"
	@OLLAMA_HOST="$(OLLAMA_HOST)" ollama list 2>/dev/null || true
	@test -f .chroma/bm25_index.pkl && echo "RAG index:   present (.chroma/)" || echo "RAG index:   missing (run 'make ingest')"

smoke:
	nl-order "I'd like to order 500Mbps FTTH for 12 Baker Street, London W1U 6TS, account holder Jane Doe, jane@example.com"

ingest:
	kb-ingest

eval:
	python -m evals.runner --model $(OLLAMA_MODEL)

eval-qa:
	python -m evals.qa_runner --model $(OLLAMA_MODEL)

lint:
	ruff check .

fmt:
	ruff format .

typecheck:
	mypy

test:
	pytest

ci: lint typecheck test

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
