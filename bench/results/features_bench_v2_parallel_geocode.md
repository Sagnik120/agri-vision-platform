# New feature paths — latency (in-process, median of runs)

| path | ms / call |
|---|---|
| intent router (1 message) | 0.0356 |
| BM25 search over 89 docs | 0.0214 |
| agentic RAG — answered first try | 0.0502 |
| agentic RAG — Hinglish, 1 rewrite | 0.0605 |
| agentic RAG — abstain (3 retrievals) | 0.029 |
| crop planner (15 crops) | 0.0106 |
| scheme matcher (10 schemes) | 0.005 |

External free APIs — cold (network) vs warm (file cache):

| call | cold ms | warm ms | speed-up |
|---|---|---|---|
| weather.forecast (geocode + forecast) | 1581.2 | 0.1316 | 12015× |
| market.best_markets (snapshot prices + ~11 geocodes) | 3613.6 | 1.663 | 2173× |
