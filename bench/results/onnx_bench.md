# CPU inference benchmark — linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification

arm64 Darwin arm, 4 threads, batch 1, median of 3 runs over 200 images; accuracy on 760 PlantVillage test images.

| backend | p50 ms | p95 ms | img/s | speed-up | accuracy | agree w/ PyTorch | model MB | load RSS MB |
|---|---|---|---|---|---|---|---|---|
| pytorch_fp32 | 17.83 | 18.28 | 55.9 | 1.0x | 0.9263 | 1.0 | 9.09 | 42.7 |
| onnxruntime_fp32 | 2.62 | 2.75 | 380.1 | 6.81x | 0.9263 | 1.0 | 9.23 | 0.5 |
| onnxruntime_int8 | 1.32 | 1.36 | 768.4 | 13.51x | 0.9303 | 0.9816 | 2.72 | 3.3 |
