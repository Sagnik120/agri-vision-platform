# New feature paths — latency (in-process, median of runs)

| path | ms / call |
|---|---|
| intent router (1 message) | 0.0356 |
| BM25 search over 89 docs | 0.0216 |
| agentic RAG — answered first try | 0.0499 |
| agentic RAG — Hinglish, 1 rewrite | 0.0597 |
| agentic RAG — abstain (3 retrievals) | 0.0286 |
| crop planner (15 crops) | 0.0104 |
| scheme matcher (10 schemes) | 0.0047 |

External free APIs — cold (network) vs warm (file cache):

| call | cold ms | warm ms | speed-up |
|---|---|---|---|
| weather.forecast (geocode + forecast) | 1657.3 | 0.1307 | 12680× |
| market.best_markets (snapshot prices + ~11 geocodes) | 18406.1 | 1.1292 | 16300× |
