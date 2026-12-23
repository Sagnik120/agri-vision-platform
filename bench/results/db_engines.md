# Database engines under load (4 uvicorn workers, median of 3 runs)

`bench/api_load.py --workers 4 --users 8 --duration 12 --runs 3 --scenarios saathi,diagnose,tracker`, expert mode mock, Apple-silicon laptop, Postgres 18 local. One variable changes per column: engine, then connection pooling.

- **saathi** = chat message: router + agentic RAG + guardrails + 2 inserts + history read (~5 DB round-trips)
- **diagnose** = photo check: pipeline + 3 inserts + sidecar file
- **tracker** = read-only: plans + task ticks

| scenario/phase | SQLite RPS | PG (no pool) RPS | PG + pool RPS | SQLite p95 ms | PG (no pool) p95 ms | PG + pool p95 ms | errors |
|---|---|---|---|---|---|---|---|
| saathi/steady | 572.7 | 231.9 | **1622.2** | 49.2 | 41.6 | **7.6** | 0.0% |
| saathi/spike | 386.2 | 199.3 | **734.5** | 292.1 | 670.3 | **149.9** | 0.0% |
| diagnose/steady | 157.2 | 117.1 | **331.5** | 118.4 | 88.1 | **33.5** | 0.0% |
| diagnose/spike | 139.3 | 130.9 | **241.9** | 784.6 | 445.0 | **418.1** | 0.0% |
| tracker/steady | 2051.1 | 902.9 | **2091.6** | 7.6 | 13.5 | **7.3** | 0.0% |
| tracker/spike | 918.3 | 350.7 | **854.4** | 113.1 | 290.9 | **124.8** | 0.0% |

**Findings**

1. Naive Postgres (a new connection per query) is *slower* than SQLite: chat 572.7 → 231.9 RPS. Each connection costs a TCP + auth round-trip, and a chat request opens ~5.
2. A per-worker connection pool (psycopg-pool, `DB_POOL=true`, the default) fixes it: chat **231.9 → 1622.2 RPS (7.0×)**, and 2.8× SQLite; p95 49.2 → 7.6 ms vs SQLite.
3. Photo diagnosis (3 writes): SQLite 157.2 → pooled Postgres 331.5 RPS, p95 118.4 → 33.5 ms. SQLite serialises writers on one file lock; Postgres has row-level concurrency.
4. Zero errors in every configuration: SQLite's 15 s busy-timeout absorbs lock contention, but at the cost of tail latency under spikes.

Why SQLite stays supported: zero setup for tests, offline demos and a single edge box. Production / multi-worker: Postgres with the pool. Same SQL on both (see `src/zone3_memory/db/engine.py`); the whole test suite runs on both engines in CI.
