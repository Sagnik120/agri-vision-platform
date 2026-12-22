# One-command entry points. `make help` lists them.
PY ?= .venv/bin/python

.PHONY: help setup test api web up eval-data eval bench demo-check
help:            ## list targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup:           ## create .venv and install backend + frontend deps
	python3 -m venv .venv && $(PY) -m pip install -r requirements.txt
	cd frontend && pnpm install
	@test -f .env || cp .env.example .env

test:            ## full pytest suite (offline, mock models, no paid APIs)
	$(PY) -m pytest

api:             ## FastAPI on :8000 (docs at /docs)
	$(PY) -m uvicorn src.api.main:app --reload --port 8000

web:             ## Next.js on :3000
	cd frontend && pnpm dev

up:              ## whole stack in Docker
	docker compose up --build

eval-data:       ## download the public eval set (PlantVillage test + Food-101 OOD, ~170 MB)
	$(PY) eval/fetch_eval_data.py --per-class 20 --far-ood 200

eval:            ## all evaluations -> eval/results/
	$(PY) eval/guardrail_eval.py
	$(PY) eval/rag_eval.py --backend lexical
	$(PY) eval/rag_abstention_eval.py --backend lexical
	$(PY) eval/rag_abstention_eval.py --backend faiss
	$(PY) eval/quality_eval.py --split test
	$(PY) eval/cv_eval.py

bench:           ## inference + API benchmarks -> bench/results/
	$(PY) bench/expert_reuse_bench.py
	$(PY) bench/onnx_bench.py --threads 4 --runs 3
	$(PY) bench/api_load.py --users 8 --duration 20 --runs 3 --expert-mode mock
