# Benchmark figure sources

Generated solely from existing JSON records; no benchmarks rerun.

## Selection and interpretation

- Detector cohort: September 16 09:32–09:34 UTC forward-pass runs paired by model SHA-256 with edge640 accuracy records. Earlier isolated YuNet and RetinaFace latency-only records are excluded: no paired RetinaFace recall exists. SFace is an embedder, not a detector.
- Resolution cohort: in320/in480/in640 accuracy records paired with September 16 15:24 UTC speed runs. The separate edge640 cohort is not merged with this sweep.
- Virtual camera: all seven fix2 OBS cases; historical base/fix1 and null-sink runs are excluded to avoid mixing publisher revisions. Exact config.label values retained.
- Recall@0.5 means confidence threshold 0.5, with matching IoU 0.5. Small means ground-truth height below 32 px. These are not official WIDER AP values.
- No normalization, interpolation, estimates, recomputed FPS, error bars, or statistical significance claims. CSVs retain JSON precision; PNG tables round only for display.
- Accuracy provider is not recorded in JSON. Current accuracy harness explicitly uses CPU for SCRFD and the OpenCV YuNet adapter; this is code context, not saved runtime evidence.
- Virtual-camera provider is a preference (cpu/gpu/none), not a recorded active provider. Model identity, hash, resolved provider and resolved input size are missing; config.input_size is null. Current harness refers to SCRFD-2.5g; do not retroactively fill run metadata from current code.
- Virtual-camera unique_fps measures newly processed frames at the publisher, not independently observed consumer delivery. Processing latency excludes separate capture and consumer costs. GPU/CPU configurations may resolve different detector input sizes.

## Discrepancies and legacy report audit

- Detector chart CSV agrees exactly with raw JSON. Resolution CSV FPS is rounded to one decimal; generated plots use raw mean_fps. Confidence-0.5 recall columns agree exactly.
- EXP-006 describes the resolution sweep as pending in its status/results even though its sweep section and raw artifacts exist. Historical text is preserved.
- perf-report/PERFORMANCE_REPORT.md sections 2/3 use rounded results.json stage/scenario values. Its section 8.5 post-fix measurements (0.46 ms capture and 47.7/20.9/16.9 ms processing) are absent from results.json. They are not used in these figures.
- perf-report is an older YuNet stage/serial-pipeline experiment; its implied FPS is not fix2 SCRFD unique FPS. Comparing them as the same measurement would be invalid.
- Artifact environment records Intel Family 6 Model 158, while perf-report labels its CPU i7-7700 (Family 6 Model 158 is not a verified CPU SKU here). Charts preserve artifact identifiers; no CPU marketing name or GPU model is inferred.
- Workspace is a release folder without .git; source-record repository commits are retained, but live Git status cannot be checked.

## Outputs: detector_accuracy_latency.png, detector_accuracy_directml_latency.png, detector_benchmark_summary.csv, detector_benchmark_summary.png

Data columns: results_by_confidence[confidence=0.5]: recall, precision, recall_by_size.small.recall; latency: mean_ms, active_provider; model.files[].sha256.

Source artifacts:

### `artifacts/benchmarks/projectblur_widerface_yunet_edge640_full.json`

Artifact SHA-256: `f5cf4d83837d5f1418d76bc7040c6f1347f360c9579c84011ed347df571ad328`

```json
{
  "run_id": "20260916T095819.994254Z",
  "recorded_at_utc": "2026-09-16T09:58:19.994254Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 229738,
        "path": "models/opencv/yunet/face_detection_yunet_2026may.onnx",
        "sha256": "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": 640,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_yunet_cpuexecutionprovider_20260916T093233.018165Z.json`

Artifact SHA-256: `84a47f9e264475f5eacb4639fab497aa492dfdf6481afc8b4d907691bdc0794c`

```json
{
  "run_id": "20260916T093233.018165Z",
  "recorded_at_utc": "2026-09-16T09:32:33.018165Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 229738,
        "path": "models/opencv/yunet/face_detection_yunet_2026may.onnx",
        "sha256": "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0"
      }
    ]
  },
  "model_label": "yunet",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_yunet_dmlexecutionprovider_20260916T093236.344683Z.json`

Artifact SHA-256: `ab8a74888bf833fdf1dcd2cd2575dc273aa36bc657a2917cdc72d5c10c6f6eb1`

```json
{
  "run_id": "20260916T093236.344683Z",
  "recorded_at_utc": "2026-09-16T09:32:36.344683Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 229738,
        "path": "models/opencv/yunet/face_detection_yunet_2026may.onnx",
        "sha256": "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0"
      }
    ]
  },
  "model_label": "yunet",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_500m_edge640_full.json`

Artifact SHA-256: `5469ddc7a2b49f7f7ccbba03ebfc299d85923ebcfba8f02b91b59974516bafe9`

```json
{
  "run_id": "20260916T143444.729231Z",
  "recorded_at_utc": "2026-09-16T14:34:44.729231Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 2524817,
        "path": "models/insightface/det_500m.onnx",
        "sha256": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": 640,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd500m_cpuexecutionprovider_20260916T093241.343648Z.json`

Artifact SHA-256: `f29ea70817892d3b09c8b644362a54cb525015cab1478d7e29a9d9b048736e10`

```json
{
  "run_id": "20260916T093241.343648Z",
  "recorded_at_utc": "2026-09-16T09:32:41.343648Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 2524817,
        "path": "models/insightface/det_500m.onnx",
        "sha256": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a"
      }
    ]
  },
  "model_label": "scrfd500m",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd500m_dmlexecutionprovider_20260916T093244.644564Z.json`

Artifact SHA-256: `213d0eb4ac8414b7d20ba627505e86d93ddd911f130fcaadbb20867d224225cc`

```json
{
  "run_id": "20260916T093244.644564Z",
  "recorded_at_utc": "2026-09-16T09:32:44.644564Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 2524817,
        "path": "models/insightface/det_500m.onnx",
        "sha256": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a"
      }
    ]
  },
  "model_label": "scrfd500m",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_2.5g_edge640_full.json`

Artifact SHA-256: `1604bee26e1aeaf82830ab50b303c506266ba4a51da4f90f5015fc33c06cc48e`

```json
{
  "run_id": "20260916T143947.864859Z",
  "recorded_at_utc": "2026-09-16T14:39:47.864859Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": 640,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_cpuexecutionprovider_20260916T093250.532634Z.json`

Artifact SHA-256: `a9835f2ae829fcd328038cf99961afb3730aeaa31b06a927f239f9bba3f9072d`

```json
{
  "run_id": "20260916T093250.532634Z",
  "recorded_at_utc": "2026-09-16T09:32:50.532634Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_dmlexecutionprovider_20260916T093255.363737Z.json`

Artifact SHA-256: `000b7bcac0a8ac992c4d360b1755750a0d9b50ab47891af136cd44943930a09f`

```json
{
  "run_id": "20260916T093255.363737Z",
  "recorded_at_utc": "2026-09-16T09:32:55.363737Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_10g_edge640_full.json`

Artifact SHA-256: `28d6a174bc37e74fcc08bb38ee5e0eabc34eb652ed927986ce2652b246af1d5d`

```json
{
  "run_id": "20260916T144451.137214Z",
  "recorded_at_utc": "2026-09-16T14:44:51.137214Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 16923827,
        "path": "models/insightface/det_10g.onnx",
        "sha256": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": 640,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd10g_cpuexecutionprovider_20260916T093259.058183Z.json`

Artifact SHA-256: `ffc210e44c2f1c97586fa9f308f4255f0d50cc755d62b79e67a30ea832e65df3`

```json
{
  "run_id": "20260916T093259.058183Z",
  "recorded_at_utc": "2026-09-16T09:32:59.058183Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 16923827,
        "path": "models/insightface/det_10g.onnx",
        "sha256": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91"
      }
    ]
  },
  "model_label": "scrfd10g",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd10g_dmlexecutionprovider_20260916T093313.611883Z.json`

Artifact SHA-256: `d8681f54cc33e72dff41ab6a3b84cce17dc02a88a473c6eeb2dece9cf6fe35af`

```json
{
  "run_id": "20260916T093313.611883Z",
  "recorded_at_utc": "2026-09-16T09:33:13.611883Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 16923827,
        "path": "models/insightface/det_10g.onnx",
        "sha256": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91"
      }
    ]
  },
  "model_label": "scrfd10g",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

## Outputs: scrfd_resolution_tradeoff.png

Data columns: model_input_size; results_by_confidence[confidence=0.5].recall and recall_by_size.small.recall; speed mean_fps, input_shape, active_provider.

Source artifacts:

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_2.5g_in320_full.json`

Artifact SHA-256: `a5b55429c0dda57d6d3c25fd2b27aa343c5f01bc5b6df3db4e9bdfb8c9d8d8a4`

```json
{
  "run_id": "20260916T152449.861004Z",
  "recorded_at_utc": "2026-09-16T15:24:49.861004Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": 320,
  "max_edge": 4096,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in320_cpuexecutionprovider_20260916T152408.326799Z.json`

Artifact SHA-256: `37e0bf2538c313c5190796a2ab7d10235d04deef744be98274d7bddf79d54228`

```json
{
  "run_id": "20260916T152408.326799Z",
  "recorded_at_utc": "2026-09-16T15:24:08.326799Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in320",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    320,
    320
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in320_dmlexecutionprovider_20260916T152410.904879Z.json`

Artifact SHA-256: `a1f662c6ff27f73e7ce533f6c938729a656712ad196c59a2eaf3297b95ce28df`

```json
{
  "run_id": "20260916T152410.904879Z",
  "recorded_at_utc": "2026-09-16T15:24:10.904879Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in320",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    320,
    320
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_2.5g_in480_full.json`

Artifact SHA-256: `b939eb6c9459c744e1d210192882fd2477a250c4205dcca873f59b09f826b0fb`

```json
{
  "run_id": "20260916T152812.281498Z",
  "recorded_at_utc": "2026-09-16T15:28:12.281498Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": 480,
  "max_edge": 4096,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in480_cpuexecutionprovider_20260916T152416.751453Z.json`

Artifact SHA-256: `ec00a4ba6c09b001854a35e80083c3e6724d7d86610ee68a50508b34859da3a4`

```json
{
  "run_id": "20260916T152416.751453Z",
  "recorded_at_utc": "2026-09-16T15:24:16.751453Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in480",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    480,
    480
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in480_dmlexecutionprovider_20260916T152418.991366Z.json`

Artifact SHA-256: `31084fd430136548a3b61829f72abbbf58470585a11ee74dd312fa3b04921170`

```json
{
  "run_id": "20260916T152418.991366Z",
  "recorded_at_utc": "2026-09-16T15:24:18.991366Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in480",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    480,
    480
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_widerface_scrfd_det_2.5g_in640_full.json`

Artifact SHA-256: `a43cc75090fe08dec8573ead482ea88b881eb3629f0a2481501fbabdc8c4c0c5`

```json
{
  "run_id": "20260916T153057.122297Z",
  "recorded_at_utc": "2026-09-16T15:30:57.122297Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "opencv-python": "5.0.0.93"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": 640,
  "max_edge": 4096,
  "config": "not recorded",
  "limitations": [
    "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP (that needs the .mat subset lists and the official toolkit).",
    "Detection runs at --max-edge to mirror the live pipeline, so recall reflects that resolution, not native/multi-scale evaluation.",
    "Only faces flagged valid in the ground truth are counted.",
    "WIDER FACE is non-commercial research data; images are never committed."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in640_cpuexecutionprovider_20260916T152421.663846Z.json`

Artifact SHA-256: `3b3f34c89ffbf4fae5d643923afee25e6392e280c9909a50939f6fa49a359334`

```json
{
  "run_id": "20260916T152421.663846Z",
  "recorded_at_utc": "2026-09-16T15:24:21.663846Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in640",
  "active_provider": "CPUExecutionProvider",
  "resolved_providers": [
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

### `artifacts/benchmarks/projectblur_onnx_scrfd2.5g_in640_dmlexecutionprovider_20260916T152425.839696Z.json`

Artifact SHA-256: `6a1b0b185d5a73823c1434aadf30a7f3b5facfde8d8ddadec6caffbf83f8b86f`

```json
{
  "run_id": "20260916T152425.839696Z",
  "recorded_at_utc": "2026-09-16T15:24:25.839696Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime": null,
      "onnxruntime-directml": "1.24.4"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "f6971100cedd660827253174b3bca46b84570f5b",
    "worktree_dirty": true
  },
  "model": {
    "files": [
      {
        "bytes": 3292009,
        "path": "models/insightface/det_2.5g.onnx",
        "sha256": "041f73f47371333d1d17a6fee6c8ab4e6aecabefe398ff32cca4e2d5eaee0af9"
      }
    ]
  },
  "model_label": "scrfd2.5g_in640",
  "active_provider": "DmlExecutionProvider",
  "resolved_providers": [
    "DmlExecutionProvider",
    "CPUExecutionProvider"
  ],
  "input_shape": [
    1,
    3,
    640,
    640
  ],
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": "not recorded",
  "limitations": [
    "Random synthetic input contains no faces; this measures the ONNX forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
    "CPU and memory utilization are not measured by this script.",
    "Thread count is locked to the given value for cross-model fairness; it may differ from the deployed configuration."
  ]
}
```

## Outputs: virtual_camera_performance.png, virtual_camera_benchmark_summary.csv, virtual_camera_benchmark_summary.png

Data columns: config.label/provider/method/fps; result.unique_fps/processing_ms_mean/processing_ms_p95.

Source artifacts:

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-ceiling-obs_20260928T020702.919682Z.json`

Artifact SHA-256: `7875cbedbfebb665f8691bd947186e485bc379735a69dee9bd4f702e5072189a`

```json
{
  "run_id": "20260928T020702.919682Z",
  "recorded_at_utc": "2026-09-28T02:07:02.919682Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 0,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-ceiling-obs",
    "method": "gaussian",
    "output": "1280x720",
    "provider": "none",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-cpu-0face_20260928T020721.749518Z.json`

Artifact SHA-256: `fa44556d062b946bc4be7e79d5ef88e414b3ba3a4702cb72d31e71f403d2cbd9`

```json
{
  "run_id": "20260928T020721.749518Z",
  "recorded_at_utc": "2026-09-28T02:07:21.749518Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 0,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-cpu-0face",
    "method": "gaussian",
    "output": "1280x720",
    "provider": "cpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-cpu-gauss1-int2_20260928T020818.910521Z.json`

Artifact SHA-256: `ca2f58ee0e72d431a8cccf4b19c28450e55ddc9a03af5bf278d7ac97de4b8f91`

```json
{
  "run_id": "20260928T020818.910521Z",
  "recorded_at_utc": "2026-09-28T02:08:18.910521Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 1,
    "fps": 30,
    "input_size": null,
    "interval": 2,
    "label": "fix2-cpu-gauss1-int2",
    "method": "gaussian",
    "output": "1280x720",
    "provider": "cpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-cpu-gauss1_20260928T020740.804973Z.json`

Artifact SHA-256: `7b37884d4487e53c182427dbfb69c31d48ae64e9fe23e03ab7203c64932e6348`

```json
{
  "run_id": "20260928T020740.804973Z",
  "recorded_at_utc": "2026-09-28T02:07:40.804973Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 1,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-cpu-gauss1",
    "method": "gaussian",
    "output": "1280x720",
    "provider": "cpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-cpu-pix1_20260928T020759.880962Z.json`

Artifact SHA-256: `3a0d69fddf57e017e3cdca7a71b45b0c5919276457b3441ddd55110031bfa97a`

```json
{
  "run_id": "20260928T020759.880962Z",
  "recorded_at_utc": "2026-09-28T02:07:59.880962Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 1,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-cpu-pix1",
    "method": "pixelate",
    "output": "1280x720",
    "provider": "cpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-gpu-gauss1_20260928T020838.091654Z.json`

Artifact SHA-256: `62176ad16fc7d062117f63e844624ca431e7adc91ec96f700fbc146ad49918a2`

```json
{
  "run_id": "20260928T020838.091654Z",
  "recorded_at_utc": "2026-09-28T02:08:38.091654Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 1,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-gpu-gauss1",
    "method": "gaussian",
    "output": "1280x720",
    "provider": "gpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

### `artifacts/benchmarks/projectblur_vcam_fps_fix2-gpu-pix1_20260928T020858.135833Z.json`

Artifact SHA-256: `e5db60742d528dd5be67bf74db9deb097722292c42c85710ae5eeeacd9d804b1`

```json
{
  "run_id": "20260928T020858.135833Z",
  "recorded_at_utc": "2026-09-28T02:08:58.135833Z",
  "environment": {
    "logical_processors": 8,
    "machine": "AMD64",
    "packages": {
      "numpy": "2.4.6",
      "onnxruntime-directml": "1.24.4",
      "opencv-python": "5.0.0.93",
      "pyvirtualcam": "0.15.0"
    },
    "platform": "Windows-11-10.0.26100-SP0",
    "process_bits": 64,
    "processor_identifier": "Intel64 Family 6 Model 158 Stepping 9, GenuineIntel",
    "python": "3.13.14"
  },
  "repository": {
    "commit": "7da1443cdb42c934c6a9f1c81c191af300c5b588",
    "worktree_dirty": true
  },
  "model": "not recorded",
  "model_label": "not recorded",
  "active_provider": "not recorded",
  "resolved_providers": "not recorded",
  "input_shape": "not recorded",
  "model_input_size": "not recorded",
  "max_edge": "not recorded",
  "config": {
    "face_size": 200,
    "faces": 1,
    "fps": 30,
    "input_size": null,
    "interval": 1,
    "label": "fix2-gpu-pix1",
    "method": "pixelate",
    "output": "1280x720",
    "provider": "gpu",
    "seconds": 15.0,
    "sink": "obs",
    "source": "1920x1080",
    "source_fps": 30,
    "warmup": 3.0
  },
  "limitations": "not recorded"
}
```

## Regeneration and preservation

```powershell
.\.venv\Scripts\python.exe scripts/generate_report_benchmarks.py
# To explicitly replace only the generated report outputs:
.\.venv\Scripts\python.exe scripts/generate_report_benchmarks.py --replace-generated
```

Requires matplotlib. Source folders and perf-report files are hashed before/after generation. validation.json lists preserved source hashes, exact plotting data, output hashes and PNG dimensions/DPI. Existing report outputs are refused by default. Rendering is deterministic within the same matplotlib/font/runtime versions.
