# CV + OOD eval

Model: **single HF expert wambugu71/crop_leaf_diseases_vit (hf)** (10 labels). Images: 960 (in-dist 120, near-OOD 640, far-OOD 200).

In-distribution accuracy **1.0**, macro-F1 **1.0** (n=117 not rejected). Zone 1 pipeline p50 latency 27.9 ms/image (CPU).

Prediction sets (calibrated, target 90%): coverage 1.0, mean size 1.0, singletons 1.0.

## Outcome per group (share of images)

| variant | group | reject | cloud (escalate) | local (answered offline) |
|---|---|---|---|---|
| full_guard | in_dist | 0.025 | 0.4083 | 0.5667 |
| full_guard | near_ood | 0.0047 | 0.8703 | 0.125 |
| full_guard | far_ood | 0.01 | 0.99 | 0.0 |
| softmax_guard_only | in_dist | 0.025 | 0.35 | 0.625 |
| softmax_guard_only | near_ood | 0.0047 | 0.5703 | 0.425 |
| softmax_guard_only | far_ood | 0.01 | 0.97 | 0.02 |
| no_ood_guard | in_dist | 0.025 | 0.35 | 0.625 |
| no_ood_guard | near_ood | 0.0047 | 0.5703 | 0.425 |
| no_ood_guard | far_ood | 0.01 | 0.97 | 0.02 |

## OOD separability (AUROC, 0.5 = chance)

| comparison | 1-top1 | 1-margin | entropy | 1-kNN sim (coverage gate) |
|---|---|---|---|---|
| in_dist_vs_near_ood | 0.9577 | 0.9549 | 0.9533 | 0.7812 |
| in_dist_vs_far_ood | 0.9949 | 0.9937 | 0.993 | 1.0 |

## Worst in-distribution classes

| class | precision | recall | F1 | n |
|---|---|---|---|---|
| crop_healthy | 1.0 | 1.0 | 1.0 | 20 |
| maize_common_rust | 1.0 | 1.0 | 1.0 | 20 |
| maize_gray_leaf_spot | 1.0 | 1.0 | 1.0 | 20 |
| maize_healthy | 1.0 | 1.0 | 1.0 | 17 |
| potato_early_blight | 1.0 | 1.0 | 1.0 | 20 |
| potato_late_blight | 1.0 | 1.0 | 1.0 | 20 |

## Failure examples (OOD image answered offline)

| image | group | true | predicted | top1 |
|---|---|---|---|---|
| 499.jpg | near_ood | crop_healthy | crop_healthy | 0.9963 |
| 630.jpg | near_ood | crop_healthy | crop_healthy | 0.9962 |
| 650.jpg | near_ood | crop_healthy | crop_healthy | 0.9961 |
| 667.jpg | near_ood | crop_healthy | crop_healthy | 0.9987 |
| 721.jpg | near_ood | crop_healthy | crop_healthy | 0.9959 |
| 742.jpg | near_ood | crop_healthy | crop_healthy | 0.9977 |
| 746.jpg | near_ood | crop_healthy | crop_healthy | 0.9979 |
| 759.jpg | near_ood | crop_healthy | crop_healthy | 0.9988 |
