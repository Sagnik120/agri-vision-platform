# API load test (expert mode: real, 1 uvicorn worker, median of 3 runs)

| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |
|---|---|---|---|---|---|---|
| health/steady | 4 | 2954.1 | 1.3 | 1.6 | 1.9 | 0.0 |
| health/spike | 16 | 1065.7 | 7.1 | 55.8 | 159.7 | 0.0 |
| diagnose/steady | 4 | 28.0 | 138.5 | 173.5 | 204.3 | 0.0 |
| diagnose/spike | 16 | 23.5 | 624.1 | 860.6 | 928.0 | 0.0 |
