# API load test (expert mode: mock, 1 uvicorn worker, median of 3 runs)

| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |
|---|---|---|---|---|---|---|
| health/steady | 8 | 2785.3 | 2.4 | 5.6 | 10.7 | 0.0 |
| health/spike | 32 | 1393.2 | 12.0 | 73.5 | 120.3 | 0.0 |
| diagnose/steady | 8 | 193.4 | 34.2 | 87.8 | 157.1 | 0.0 |
| diagnose/spike | 32 | 133.1 | 185.7 | 531.8 | 1081.9 | 0.0 |
