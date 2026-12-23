# API load test (expert mode: mock, DB: postgres, 4 uvicorn worker(s), median of 3 runs)

| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |
|---|---|---|---|---|---|---|
| saathi/steady | 8 | 231.9 | 33.9 | 41.6 | 50.8 | 0.0 |
| saathi/spike | 32 | 199.3 | 53.2 | 670.3 | 1338.6 | 0.0 |
| diagnose/steady | 8 | 117.1 | 59.7 | 88.1 | 102.6 | 0.0 |
| diagnose/spike | 32 | 130.9 | 228.6 | 445.0 | 487.5 | 0.0 |
| tracker/steady | 8 | 902.9 | 8.1 | 13.5 | 18.9 | 0.0 |
| tracker/spike | 32 | 350.7 | 51.1 | 290.9 | 437.2 | 0.0 |
