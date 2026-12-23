# API load test (expert mode: mock, DB: postgres, 4 uvicorn worker(s), median of 3 runs)

| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |
|---|---|---|---|---|---|---|
| saathi/steady | 8 | 1622.2 | 4.4 | 7.6 | 9.2 | 0.0 |
| saathi/spike | 32 | 734.5 | 18.5 | 149.9 | 248.9 | 0.0 |
| diagnose/steady | 8 | 331.5 | 19.8 | 33.5 | 36.5 | 0.0 |
| diagnose/spike | 32 | 241.9 | 71.1 | 418.1 | 654.3 | 0.0 |
| tracker/steady | 8 | 2091.6 | 3.3 | 7.3 | 11.2 | 0.0 |
| tracker/spike | 32 | 854.4 | 18.8 | 124.8 | 194.3 | 0.0 |
