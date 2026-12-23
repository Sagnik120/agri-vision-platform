# New feature paths — latency (in-process, median of runs)

| path | ms / call |
|---|---|
| intent router (1 message) | 0.0359 |
| BM25 search over 89 docs | 0.0217 |
| agentic RAG — answered first try | 0.0502 |
| agentic RAG — Hinglish, 1 rewrite | 0.0601 |
| agentic RAG — abstain (3 retrievals) | 0.0283 |
| crop planner (15 crops) | 0.0105 |
| scheme matcher (10 schemes) | 0.005 |

External free APIs — cold (network) vs warm (file cache):

| call | cold ms | warm ms | speed-up |
|---|---|---|---|
| weather.forecast (geocode + forecast) | 1613.4 | 0.1255 | 12856× |
| market.best_markets (snapshot prices + ~11 geocodes) | 3227.1 | 1.5073 | 2141× |
