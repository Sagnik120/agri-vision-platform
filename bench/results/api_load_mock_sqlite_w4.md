# API load test (expert mode: mock, DB: sqlite, 4 uvicorn worker(s), median of 3 runs)

| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |
|---|---|---|---|---|---|---|
| saathi/steady | 8 | 572.7 | 6.2 | 49.2 | 113.6 | 0.0 |
| saathi/spike | 32 | 386.2 | 31.7 | 292.1 | 655.4 | 0.0 |
| diagnose/steady | 8 | 157.2 | 26.2 | 118.4 | 223.8 | 0.0 |
| diagnose/spike | 32 | 139.3 | 122.6 | 784.6 | 1500.7 | 0.0 |
| tracker/steady | 8 | 2051.1 | 3.3 | 7.6 | 12.3 | 0.0 |
| tracker/spike | 32 | 918.3 | 18.4 | 113.1 | 183.1 | 0.0 |
