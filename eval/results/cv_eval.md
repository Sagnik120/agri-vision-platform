# CV + OOD eval

Model: **fine-tuned MoE (ONNX MobileNetV3 experts)** (29 labels). Images: 960 (in-dist 760, near-OOD 0, far-OOD 200).

In-distribution accuracy **0.8077**, macro-F1 **0.7724** (n=754 not rejected). Zone 1 pipeline p50 latency 56.7 ms/image (CPU).

Prediction sets (calibrated, target 90%): coverage 0.8369, mean size 3.0, singletons 0.0.

## Outcome per group (share of images)

| variant | group | reject | cloud (escalate) | local (answered offline) |
|---|---|---|---|---|
| full_guard | in_dist | 0.0079 | 0.6355 | 0.3566 |
| full_guard | near_ood | 0.0 | 0.0 | 0.0 |
| full_guard | far_ood | 0.01 | 0.99 | 0.0 |
| softmax_guard_only | in_dist | 0.0079 | 0.6224 | 0.3697 |
| softmax_guard_only | near_ood | 0.0 | 0.0 | 0.0 |
| softmax_guard_only | far_ood | 0.01 | 0.865 | 0.125 |
| no_ood_guard | in_dist | 0.0079 | 0.6224 | 0.3697 |
| no_ood_guard | near_ood | 0.0 | 0.0 | 0.0 |
| no_ood_guard | far_ood | 0.01 | 0.865 | 0.125 |

## OOD separability (AUROC, 0.5 = chance)

| comparison | 1-top1 | 1-margin | entropy | 1-kNN sim (coverage gate) |
|---|---|---|---|---|
| in_dist_vs_near_ood | None | None | None | None |
| in_dist_vs_far_ood | 0.8499 | 0.8417 | 0.8486 | 1.0 |

## Worst in-distribution classes

| class | precision | recall | F1 | n |
|---|---|---|---|---|
| cherry_powdery_mildew | 0.4167 | 0.25 | 0.3125 | 20 |
| tomato_yellow_leaf_curl_virus | 0.625 | 0.2632 | 0.3704 | 19 |
| tomato_septoria_leaf_spot | 0.6667 | 0.5 | 0.5714 | 20 |
| strawberry_leaf_scorch | 0.4595 | 0.85 | 0.5965 | 20 |
| pepper_bacterial_spot | 0.56 | 0.7 | 0.6222 | 20 |
| peach_bacterial_spot | 0.5484 | 0.85 | 0.6667 | 20 |
| potato_late_blight | 0.9167 | 0.55 | 0.6875 | 20 |
| tomato_early_blight | 0.7 | 0.7 | 0.7 | 20 |
