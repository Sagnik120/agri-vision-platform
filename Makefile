# One-command entry points. `make help` lists them.
PY ?= .venv/bin/python

.PHONY: help setup test test-pg api web up eval-data eval eval-gemini bench bench-db mandi-snapshot demo-check
help:            ## list targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup:           ## create .venv and install backend + frontend deps
	python3 -m venv .venv && $(PY) -m pip install -r requirements.txt
	cd frontend && pnpm install
	@test -f .env || cp .env.example .env

test:            ## full pytest suite (offline, mock models, no paid APIs)
	$(PY) -m pytest

test-pg:         ## same suite on PostgreSQL (needs DATABASE_URL)
	@test -n "$$DATABASE_URL" || (echo "set DATABASE_URL=postgresql://..." && exit 1)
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
	$(PY) eval/saathi_eval.py
	$(PY) eval/farm_cycle_eval.py

eval-gemini:     ## live LLM evals on the Gemini FREE tier (needs GEMINI_ENABLED=true + key; ~20 calls)
	$(PY) eval/saathi_eval.py --gemini --n 8 --u 4

mandi-snapshot:  ## refresh the offline mandi price snapshot from data.gov.in (free)
	$(PY) scripts/refresh_mandi_snapshot.py

bench:           ## inference + API benchmarks -> bench/results/
	$(PY) bench/expert_reuse_bench.py
	$(PY) bench/onnx_bench.py --threads 4 --runs 3
	$(PY) bench/api_load.py --users 8 --duration 20 --runs 3 --expert-mode mock

bench-db:        ## SQLite vs PostgreSQL (pool on/off), 4 workers, write-heavy endpoints (needs DATABASE_URL)
	$(PY) bench/api_load.py --users 8 --duration 12 --runs 3 --workers 4 --scenarios saathi,diagnose,tracker --db sqlite --tag sqlite_w4
	DB_POOL=false $(PY) bench/api_load.py --users 8 --duration 12 --runs 3 --workers 4 --scenarios saathi,diagnose,tracker --db postgres --tag postgres_w4_nopool
	$(PY) bench/api_load.py --users 8 --duration 12 --runs 3 --workers 4 --scenarios saathi,diagnose,tracker --db postgres --tag postgres_w4_pool
