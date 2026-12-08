# ProjectBlur Experiments

Record only measured values. Use `Not yet measured` when results do not exist.
Inputs must be synthetic, public-domain, or explicitly authorized.

Successful CLI performance runs are saved automatically as immutable,
timestamped JSON files under `artifacts/benchmarks/`. Raw runs are never
rewritten. A paper-facing summary must cite every included source artifact,
state exclusions and aggregation, preserve configuration and environment
metadata, and keep latency, accuracy, browser, and transport experiments
separate unless an integrated procedure measured them together.

## EXP-001 — RetinaFace adapter compatibility baseline

- Date: To be confirmed
- Status: Planned
- Related decision: `DEC-001`
- Related research: `research/external_repositories/retinaface.md`
- Hardware: To be confirmed
- Software environment: Python and `retina-face` versions to be confirmed
- Dataset or test input: Authorized evaluation set to be confirmed

### Objective

Confirm that the adapter works with a pinned published package and establish a
reproducible CPU baseline for later detector comparisons.

### Hypothesis

The adapter will normalize valid RetinaFace output without changes to the
ProjectBlur result contract.

### Compared Approaches

- RetinaFace through `RetinaFaceDetector`
- YuNet baseline implemented separately in `EXP-004`

### Metrics

- Average latency and P95 latency
- FPS under a defined sequential workload
- CPU and memory usage
- Precision, recall, false positives, and false negatives on an authorized set

### Procedure

To be defined with fixed package versions, hardware metadata, warm-up policy,
input resolution, dataset authorization, and benchmark script path before the
experiment starts.

### Results

Not yet measured.

### Interpretation

Not yet measured.

### Conclusion

Need more testing.

### Artifacts

- Script path: To be created
- Config path: To be created if required
- Result file path: `artifacts/benchmarks/` (planned)
- Chart path: `artifacts/charts/` (planned)
- Log path: To be confirmed; logs must contain no biometric data

## EXP-002 — SIFT recognition baseline comparison

- Date: To be confirmed
- Status: Planned
- Related decision: None; no adoption decision has been made
- Related research: `research/papers/sift_features_for_face_recognition/research_note.md`
- Hardware: To be confirmed
- Software environment: To be confirmed
- Dataset or test input: Authorized evaluation set to be confirmed

### Objective

Determine whether aligned SIFT-based matching provides useful accuracy,
privacy-risk, or CPU trade-offs for ProjectBlur compared with a modern
fixed-size face-embedding baseline.

### Hypothesis

SIFT may tolerate limited scale, rotation, and partial occlusion, but its
variable descriptor count may make whitelist matching slower and less scalable.

### Compared Approaches

- Original SIFT matching on aligned face crops
- PDSIFT-inspired boundary handling, if it can be reproduced faithfully
- A modern embedding baseline to be selected

### Metrics

- Average and P95 latency
- CPU and memory usage
- False authorization and false rejection rates
- Robustness across scale, pose, illumination, occlusion, compression, and blur
- Matching cost as whitelist size increases

### Procedure

To be defined before execution. It must fix alignment, crop padding, feature
settings, matching policy, thresholds, hardware, software versions, input
authorization, and warm-up/repetition rules.

### Results

Not yet measured.

### Interpretation

Not yet measured.

### Conclusion

Need more testing.

### Artifacts

- Script path: To be created
- Config path: To be created if required
- Result file path: `artifacts/benchmarks/` (planned)
- Chart path: `artifacts/charts/` (planned)
- Log path: To be confirmed; logs must contain no identity or biometric data

## EXP-003 — TensorFlow and OpenVINO RetinaFace live-backend comparison

- Date: 2026-07-14
- Status: In progress; synthetic latency comparison complete, accuracy pending
- Related decision: `DEC-001`, `DEC-002`
- Related research:
  `research/experiments/retinaface_tensorflow_live_baseline.md`
  and `research/experiments/openvino_retinaface_trial.md`
- Hardware: Windows x64, Intel64 Family 6 Model 151 Stepping 2, 12 logical
  processors; exact retail CPU name not available
- Software environment: Python 3.12.10; package versions recorded in the
  research note and result artifact
- Dataset or test input: Synthetic blank frames for latency diagnostics;
  authorized face evaluation set not yet supplied

### Objective

Determine whether an OpenVINO RetinaFace backend materially improves sustained
live-preview latency while preserving the ProjectBlur detection schema and
acceptable face-detection behavior.

### Compared Approaches

- `retina-face 0.0.18` with TensorFlow 2.21.0
- Open Model Zoo `retinaface-resnet50-pytorch` with OpenVINO 2026.2.1

### Metrics

- Cold-start, warm median, average, and P95 latency
- Sustained sequential FPS at fixed input resolution
- CPU and memory use
- Detection agreement on authorized images
- Small-face and distant-face false negatives
- End-to-end browser pipeline FPS

### Current Results

The 30-iteration fixed-resolution comparison is saved in
`artifacts/benchmarks/retinaface_openvino_trial_2026-07-14.json`. At 640x360,
OpenVINO AUTO averaged 0.1641 seconds (6.09 FPS) with P95 0.1718 seconds.
TensorFlow CPU with upscaling disabled averaged 0.6783 seconds (1.47 FPS) with
P95 0.7117 seconds. OpenVINO GPU was slower than CPU on this machine at 1.31
FPS. Inputs were blank synthetic frames, so these values measure latency only.

A same-machine repeat on 2026-07-17 used the same 640x360 all-black input,
three warm-ups, and 30 sequential adapter calls. The exact console results were
preserved in
`artifacts/benchmarks/detector_latency_repeat_2026-07-17_console.json`:

| Backend | Device | Mean latency | P95 latency | Mean throughput |
| --- | --- | ---: | ---: | ---: |
| YuNet | CPU | 4.571 ms | 5.007 ms | 218.784 FPS |
| OpenVINO RetinaFace | AUTO | 154.133 ms | 172.779 ms | 6.488 FPS |
| TensorFlow RetinaFace | CPU | 557.959 ms | 611.162 ms | 1.792 FPS |

By mean latency, OpenVINO was 33.72 times slower than YuNet, TensorFlow was
122.07 times slower than YuNet, and TensorFlow was 3.62 times slower than
OpenVINO in this repeat. Only YuNet stayed below the 33.333 ms mean frame
budget corresponding to 30 FPS. This is a repeated latency ranking, not a
detector-accuracy or end-to-end product result.

After automatic recording was implemented, a second sequential repeat on the
same date verified that each backend produced its own immutable raw record:

| Backend | Device | Mean latency | P95 latency | Mean throughput |
| --- | --- | ---: | ---: | ---: |
| YuNet | CPU | 5.130 ms | 6.389 ms | 194.919 FPS |
| OpenVINO RetinaFace | AUTO | 161.243 ms | 173.093 ms | 6.202 FPS |
| TensorFlow RetinaFace | CPU | 579.648 ms | 609.054 ms | 1.725 FPS |

The run order was YuNet, OpenVINO, then TensorFlow; no randomized order,
cooldown, CPU utilization, or thermal state was recorded. These files verify
recording and provide additional raw observations, but should not be used as a
formal multi-run statistical comparison until the paper protocol defines
repetition, ordering, and aggregation:

- `artifacts/benchmarks/projectblur_detector_yunet_adapter_cpu_20260716T191400.616166Z.json`
- `artifacts/benchmarks/projectblur_detector_openvino_adapter_auto_20260716T191401.197728Z.json`
- `artifacts/benchmarks/projectblur_detector_tensorflow_adapter_cpu_20260716T191407.639099Z.json`

Manual browser observations reported 5.1 pipeline FPS at frame 367 with the
default `AUTO` setting and 5.3 pipeline FPS at frame 84 with explicit `CPU`;
both runs reported zero faces blurred. Because the run lengths and other test
conditions were not controlled, this only supports treating `AUTO` and `CPU`
as practically similar pending a repeated benchmark.

A later 480-pixel capture observation reported 5.5 pipeline FPS at frame 56
with zero faces blurred. Its device setting was not recorded, so the roughly
7.8% increase over 5.1 FPS is not a controlled resolution comparison. It is
consistent with smaller capture and JPEG overhead while RetinaFace inference
continues at the fixed 640x640 model shape.

### Remaining Procedure

1. Run detection agreement and privacy-critical false-negative tests only on an
   explicitly authorized face set.
2. Measure CPU and memory utilization under sustained browser input.
3. Add tracking and define safe behavior when a detection becomes stale.
4. Select or reject a production detector only after comparable accuracy and
   latency results exist.

### Artifacts

- TensorFlow diagnostic:
  `artifacts/benchmarks/retinaface_tensorflow_live_baseline_2026-07-14.json`
- OpenVINO comparison:
  `artifacts/benchmarks/retinaface_openvino_trial_2026-07-14.json`
- Same-machine three-backend repeat:
  `artifacts/benchmarks/detector_latency_repeat_2026-07-17_console.json`
- Automatic-recording verification runs: the three timestamped detector files
  listed above
- Reproducible script: `benchmarks/retinaface_backend_benchmark.py`

## EXP-004 — YuNet CPU real-time baseline

- Date proposed: 2026-07-14
- Status: In progress; latency and browser-performance gates pass, accuracy pending
- Reference: OpenVINO RetinaFace ResNet50 on `AUTO` and explicit `CPU`
- Candidate: OpenCV YuNet through `cv.FaceDetectorYN`
- Detailed plan: `research/experiments/yunet_realtime_baseline_plan.md`

### Objective

Determine whether a lightweight detector can remove the dominant per-frame
inference bottleneck while continuing to detect on every submitted frame. Do
not select a production detector from latency alone.

### Required Measurements

1. Run the same cold-start, warm-up, mean, median, P95, minimum, maximum, and
   throughput procedure used by EXP-003.
2. Measure the complete server function and manual browser pipeline using a
   fixed source, resolution, run length, and device setting.
3. Compare detections on explicitly authorized faces grouped by approximate
   face size, pose, occlusion, lighting, and motion blur.
4. Record CPU and memory use under sustained input.
5. Treat missed faces as privacy-critical and retain blur-by-default behavior
   whenever detection or later tracking is uncertain.

### Selection Rule

YuNet may become the live prototype candidate only if it materially improves
latency and its authorized-input face misses are understood and acceptable for
the prototype. RetinaFace remains the reference. Tracking is evaluated after
this comparison because detector skipping needs an explicit new-face and
stale-track privacy policy.

### 30 FPS Checkpoints

The first implementation checkpoint is an isolated YuNet adapter with stage
timing. The provisional targets are adapter P95 at or below 15 ms, complete
server processing P95 at or below 25 ms, and at least 30 browser output FPS for
300 controlled frames. If detector latency passes but the JPEG round trip does
not, the next checkpoint returns detection metadata and performs blur rendering
on the browser canvas with latest-frame dropping and full-frame fail-safe blur
for missing or stale results. Detection-update FPS and displayed-output FPS must
be reported separately.

### Current Results

The official dynamic-input `face_detection_yunet_2026may.onnx` model was tested
through OpenCV 5.0.0 on CPU with all-black, zero-face inputs. After three
warm-ups, 30 measured 640x360 adapter calls averaged 5.40 ms with P95 6.12 ms
(185.18 FPS). The complete decode, detection, blur, and encode function averaged
6.11 ms with P95 6.92 ms (163.67 FPS).

The 2026-07-17 same-machine adapter repeat averaged 4.571 ms with P95 5.007 ms
(218.784 FPS). Its OpenVINO and TensorFlow comparison results are tabulated in
`EXP-003` and preserved with the exact YuNet values in
`artifacts/benchmarks/detector_latency_repeat_2026-07-17_console.json`. The
repeat confirms the latency ranking but does not replace the separate initial
pipeline measurement or provide accuracy evidence.

At 480x270, adapter mean/P95 were 3.21/4.06 ms and complete-function mean/P95
were 3.62/4.11 ms. A separate 30-request local Uvicorn/curl test at 640x360
averaged 8.40 ms with P95 9.20 ms (119.02 requests per second). Every input
contained zero faces, so none of these values measure detection accuracy or the
cost of blurring real face regions.

The adapter and server latency gates pass. The existing JPEG transport remains
unchanged. A manual screen-share run continued beyond frame 4,800 and reported
three spot readings of 86.2, 74.1, and 78.7 pipeline FPS, with 0, 2, and 1 faces
blurred respectively. Detection was 5.5–6.9 ms and server time was 7.5–10.2 ms.
This provisionally passes the browser performance gate.

The result does not pass an accuracy gate because browser, exact resolution,
visible-face ground truth, missed/unblurred frames, and CPU/RAM use were not
recorded. In particular, the zero-face result at frame 2511 cannot be classified
as correct or as a privacy-critical miss. OpenVINO RetinaFace remains the
default until authorized face misses and small-face behavior are evaluated.

A later automatic schema v1 screen-share run recorded 7,898 samples over
219.614 seconds at a 640x386 capture size. Overall throughput was 36.01 FPS;
median/P95/P99 processing times were 24.2/30.2/36.6 ms, and 2.444% of samples
exceeded the 33.333 ms budget. Detector and server P95 were 7.215 and 9.706 ms.
No iteration over 50 ms was request/server dominated, so the current evidence
does not justify changing the JPEG transport to improve this performance case.

The run also exposed an instrumentation problem: five blocking
`requestAnimationFrame` waits consumed 35.592 seconds, including one 26.011
second wait. Fifteen of the remaining 20 iterations over 50 ms were dominated
by capture/JPEG. These stalls explain the visible pauses without implicating
YuNet. The raw 2.65 MB export remains local; its SHA-256 and derived summary are
stored in `artifacts/benchmarks/yunet_trial_2026-07-14.json`.

### Instrumentation Follow-Up

The browser records every retained live iteration automatically, up to 50,000
samples per session. Schema v2 measures the blocking processing path through
returned-image decode but observes animation-frame presentation callbacks
without awaiting them. It adds visibility events, 30-sample warm-up markers,
capture-stall markers, and a steady-state summary. This prevents the metrics
recorder itself from freezing the sequential loop when a tab is hidden.

Schema v1 and v2 processing values must not be combined into one distribution.
The first automatic run remains useful evidence because its per-stage values
show exactly which waits were browser-side.

On 2026-07-16 the live preview advanced to schema v3: the server returns face
boxes and the browser renders a source-resolution canvas instead of decoding a
returned JPEG. New v3 measurements must be analyzed separately from the v1/v2
results below.

Two schema v2 sessions then recorded 7,425 combined samples. Combined processing
throughput was 46.986 FPS with 19.5/25.9/35.8 ms median/P95/P99. Across 6,362
visible samples, throughput was 50.324 FPS with 23.9 ms P95. A deliberately
hidden session recorded a 3.427 second presentation-callback delay without
blocking the processing metric, confirming that the schema v2 change worked.

Background execution remains limited by browser policy. During the longest
hidden interval, eight consecutive capture/JPEG calls took approximately one
second each. Ten of 16 capture stalls occurred while hidden. Detector/server
P95 stayed below 8.4/11.0 ms in both sessions. Therefore, visible-tab web
performance passes; reliable background processing is not established and
would require a separately evaluated worker/media pipeline or a non-browser
runtime. Accuracy remains pending.

### Artifacts

- Machine-readable results:
  `artifacts/benchmarks/yunet_trial_2026-07-14.json`
- Same-machine three-backend repeat:
  `artifacts/benchmarks/detector_latency_repeat_2026-07-17_console.json`
- Adapter and benchmark interpretation:
  `research/experiments/yunet_realtime_baseline_plan.md`
- Model provenance: `research/external_repositories/yunet.md`
- Reproducible script: `benchmarks/retinaface_backend_benchmark.py`

## EXP-005 — Full-resolution anonymization and Windows virtual-camera output

- Date proposed: 2026-07-16
- Status: In progress; native synthetic output checkpoint complete, authorized
  capture and application trials pending
- Related decisions: `DEC-006`, `DEC-008`
- Inputs: explicitly authorized webcam and screen sources; synthetic frames for
  offline protocol tests

### Objective

Determine whether reduced-resolution detection can drive privacy-safe blur on
full-resolution frames and sustain a ProjectBlur-owned Windows 11 virtual
camera without a browser JPEG output round trip.

### Required Measurements

- 1280x720 and 1920x1080 output FPS plus median/P95 end-to-end latency.
- Capture, resize, detection, coordinate mapping, blur, publish, native read,
  pixel conversion, and Media Foundation delivery time.
- CPU, memory, shared-memory bandwidth, dropped frames, and stale-frame events.
- Detection misses and blur flicker for authorized webcam and screen inputs.
- Enumeration and sustained streaming in Windows Camera, Zoom, Meet, and Teams.

### Current Results

Seven offline tests validate full-resolution coordinate mapping and the
latest-only BGRA shared-memory contract. A C++ layout check confirms the native
header is 56 bytes with the sequence field at byte 16. A synthetic 4x3 BGRA
frame crossed from the Python publisher to the native Windows mapping reader
with matching sequence, dimensions, and 48-byte payload. The official
Microsoft Virtual Camera sample built with Visual C++ 19.44 and Windows SDK
10.0.26100.

The live browser now freezes a source-resolution frame, sends only a reduced
JPEG to `/api/detect`, receives bounding boxes, and blurs those regions on a
source-resolution canvas. Automated tests cover the detection-only response and
the legacy JPEG endpoint. Authorized visual comparison and schema v3 browser
performance measurements remain pending.

The ProjectBlur x64 Media Foundation source, registrar, build/install/remove
scripts, fail-black source behavior, and synthetic publisher benchmark are now
implemented. On Windows 11 build 26200, the camera registered as `ProjectBlur
Camera (Windows Virtual Camera)` and streamed through an actual Media Foundation
source reader. The first 720p trial exposed 15.6 ms `Sleep` granularity: total
delivery stayed at 30.1 FPS but 41 of 301 source frames were not observed and 41
samples were duplicates. Replacing that pacing with a high-resolution waitable
timer removed the issue in the repeated trials below.

| Output | Delivered | Unique / samples | Missing / duplicate / fallback | Publish mean / P95 | Read P95 | Frame-age P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1280x720 BGRA to NV12 | 30.1 FPS | 301 / 301 | 0 / 0 / 0 | 0.307 / 0.353 ms | 34.177 ms | 95.144 ms |
| 1920x1080 BGRA to NV12 | 30.1 FPS | 301 / 301 | 0 / 0 / 0 | 0.734 / 0.867 ms | 34.610 ms | 105.380 ms |

Each measured interval was 10 seconds after 1.5 seconds of warm-up. The Python
publisher achieved approximately 30.0 FPS in both runs. Using the earlier 45.1
FPS browser log only as an optional serial-cost baseline, the measured publish
copy estimates 44.48 FPS at 720p (1.37% reduction) and 43.65 FPS at 1080p
(3.20% reduction). Those two values are calculations, not integrated detector
measurements. The virtual camera itself is intentionally capped at 30 FPS.

The benchmark uses only generated BGRA pixels and does not establish detection
accuracy, blur safety, CPU/RAM usage, webcam/screen ingestion, browser
integration, release signing, or compatibility with Camera, Zoom, Meet, or
Teams. The machine-readable results are
`artifacts/benchmarks/projectblur_virtual_camera_720p_2026-07-16.json` and
`artifacts/benchmarks/projectblur_virtual_camera_1080p_2026-07-16.json`.

A 2026-07-17 720p automatic-recording verification repeated the 1.5-second
warm-up and 10-second measurement. It delivered 301 samples at 30.1 FPS with
301 unique source frames and zero unobserved, duplicate, or fallback samples.
Publisher mean/P95 were 0.364/0.806 ms, native read P95 was 36.505 ms, and frame
age P95 was 100.599 ms. The immutable raw record, including installed DLL hash
and Git/environment provenance, is
`artifacts/benchmarks/projectblur_virtual_camera_1280x720_30fps_20260716T191552.660919Z.json`.
This repeat validates the automatic recorder and transport behavior only; its
publish timing does not replace a pre-defined multi-run aggregate.

### Selection Rule

The native output may be described only as an installed synthetic prototype.
Do not describe the integrated anonymization product as ready until removal,
authorized sustained capture, detector-failure handling, application
compatibility, and release-signature validation pass. Performance alone cannot
establish privacy safety.

## EXP-006 — Production face-detector model selection across hardware tiers and execution providers

- Date proposed: 2026-09-15
- Status: In progress; production model selected (SCRFD-2.5g) from YuNet + SCRFD
  at 640 px; recall-vs-resolution sweep, Tier A/C matrix, and official AP pending
- Related decision: `DEC-010`; `DEC-011` (selection recorded here); builds on the
  `DEC-003`, `DEC-004`, `DEC-005` prototype trials
- Reference: OpenVINO RetinaFace ResNet50 (accuracy reference); YuNet (current
  prototype default)
- Candidates: YuNet, RetinaFace (ResNet50 and MobileNet), SCRFD; optional
  YOLO-face variant only where a GPU tier exists
- Inputs: WIDER FACE (public) for accuracy; explicitly authorized live-scenario
  clips for domain checks; synthetic frames for latency-only diagnostics
- Detailed plan: To be created under `research/experiments/`

### Objective

Select the production face detector by measuring detection recall and speed
across representative end-user hardware and execution providers, treating recall
on small and occluded faces as the privacy-critical criterion rather than FPS.

### Hypothesis

A single ONNX detector, with an input-resolution control, can meet a recall
floor on the WIDER FACE hard split while staying within the per-frame latency
budget on the mid CPU tier, and can exceed the 30 FPS target on a GPU (DirectML)
tier.

### Compared Approaches

- YuNet (current prototype default)
- RetinaFace ResNet50 (accuracy reference) and RetinaFace MobileNet
- SCRFD
- Optional: a YOLO-face variant, measured only on a GPU tier and reported
  separately

### Hardware Tiers

Exact retail parts to be confirmed before execution.

- Tier A: CPU-only laptop (about 4 cores, integrated GPU) — worst realistic case
- Tier B: mid desktop CPU (for example, the i7-7700 development machine)
- Tier C: desktop with a discrete GPU through DirectML

### Metrics

Accuracy (hardware-independent, measured once):

- Recall at a fixed confidence, overall and per WIDER FACE split
  (easy / medium / hard)
- Recall by approximate face size; small-face recall is the privacy-critical
  value
- Precision and false positives; AP or mAP per split
- Recall versus input-resolution curve

Speed (per hardware tier and per execution provider):

- Mean, median, and P95 latency; sustained FPS end to end in the fit-and-detect
  path
- Model load time, resident memory, and model file size
- Fraction of frames over the 33.333 ms (30 FPS) budget

Operational:

- Model and weights licence; CPU-only versus GPU-required; dependency weight
- CPU/GPU numerical parity for the same input

### Procedure

To be defined before execution and fixed for all candidates: ONNX Runtime
version and providers, locked intra-op and inter-op thread counts, warm-up and
repetition counts, interleaved run ordering to average thermal drift, fixed
input resolutions, WIDER FACE authorization and version, and the benchmark
script path. Accuracy and latency are recorded separately; a latency-only
synthetic run must never be reported as accuracy. Logs and artifacts must
contain no images, identities, or biometric data — only aggregate metrics.

### Selection Rule

Choose the model with the highest WIDER FACE hard-split (small-face) recall that
stays within the per-frame latency budget on the mid CPU tier (Tier B). FPS and
GPU speed-ups are secondary and cannot override a recall deficit, because a
missed face is a privacy failure. If the outcome changes the default detector,
supersede `DEC-005` explicitly and record the production selection.

### Preliminary Results (raw ONNX Runtime inference only)

`benchmarks/onnx_inference_benchmark.py` times a model's ONNX Runtime forward
pass on a chosen execution provider with a locked thread count. It does not run
detector decode/NMS, uses no real faces, and measures no accuracy; it
establishes the CPU-versus-DirectML latency gap `DEC-010` assumes and gives a
first speed ranking of the detector candidates. Tier B machine (i7-7700, 4C/8T,
Windows 11, onnxruntime-directml), `intra_op_num_threads=4`, input `1x3x640x640`,
5 warm-ups, 50 measured iterations of random synthetic input:

| Detector | CPU mean / P95 (ms) | DirectML mean / P95 (ms) | DirectML speed-up |
| --- | ---: | ---: | ---: |
| YuNet | 27.30 / 34.03 | 15.07 / 17.92 | 1.8x |
| SCRFD-500m | 31.99 / 40.20 | 21.25 / 28.10 | 1.5x |
| SCRFD-2.5g | 64.37 / 71.38 | 12.40 / 14.77 | 5.2x |
| SCRFD-10g | 235.98 / 265.67 | 21.51 / 28.46 | 11.0x |
| RetinaFace-MobileNet0.25 | 31.69 / 39.86 | 17.56 / 22.14 | 1.8x |
| RetinaFace-MobileNet0.50 | 93.43 / 108.03 | 23.38 / 26.74 | 4.0x |
| RetinaFace-ResNet50 | 854.68 / 994.86 | 48.63 / 55.55 | 17.6x |

SFace recognition (input `1x3x112x112`): CPU 27.27 / 29.03 ms, DirectML
5.48 / 5.84 ms (4.97x).

Observations (latency only, not a selection):

- DirectML helps most on the heavier models (SCRFD-10g 11.0x, ResNet50 17.6x),
  validating the `DEC-010` GPU path.
- On CPU only YuNet, SCRFD-500m, and RetinaFace-MobileNet0.25 approach the
  33.3 ms (30 FPS) budget; heavier detectors need the GPU tier.
- Measurements ran on a shared development machine; per-run variance is visible
  (an earlier isolated YuNet CPU run measured 19.1 ms versus 27.3 ms here), so
  std is recorded and the paper protocol must fix ordering, cooldown, and
  repetition before these are treated as a formal aggregate.

Immutable records (with Git revision, weights SHA-256, and environment):
`artifacts/benchmarks/projectblur_onnx_*.json`. These are latency-only
observations, not the pre-defined multi-run aggregate, the hardware-tier matrix,
or the recall evidence the selection rule requires.

### Preliminary Accuracy (WIDER FACE recall: YuNet vs SCRFD)

`benchmarks/widerface_accuracy_benchmark.py` runs a detector on the full WIDER
FACE validation set (3,226 images, 37,399 valid ground-truth faces) at the
pipeline's detection resolution (`--max-edge 640`), matching detections to
ground truth at IoU 0.5, so recall reflects what the live app would actually
blur. This is a size-stratified recall/precision protocol, not the official
WIDER Easy/Medium/Hard AP. YuNet runs through the OpenCV adapter; SCRFD through
the ONNX Runtime adapter (`src/projectblur/detection/scrfd_detector.py`).

At confidence 0.50 (latency columns cross-referenced from the raw-ORT speed
harness at 1x3x640x640, `intra_op=4`, Tier B):

| Detector | Recall | Precision | Small <32px | Medium | Large | CPU ms | DirectML ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| YuNet | 0.422 | 0.722 | 0.232 | 0.796 | 0.929 | 27.3 | 15.1 |
| SCRFD-500m | 0.382 | 0.888 | 0.185 | 0.767 | 0.921 | 32.0 | 21.3 |
| SCRFD-2.5g | 0.437 | 0.896 | 0.242 | 0.828 | 0.936 | 64.4 | 12.4 |
| SCRFD-10g | 0.494 | 0.892 | 0.307 | 0.873 | 0.960 | 236.0 | 21.5 |

Small-face recall at confidence 0.30 (the privacy-critical operating point):
YuNet 0.293, SCRFD-500m 0.320, SCRFD-2.5g 0.395, SCRFD-10g 0.475.

Observations (size-stratified recall, not official AP):

- SCRFD-10g leads recall at every size (small-face 0.307 @0.5 and 0.475 @0.3 vs
  YuNet 0.232 / 0.293) but is far the slowest on CPU (236 ms, ~4 FPS); it only
  meets the frame budget on DirectML (21.5 ms).
- SCRFD-2.5g beats YuNet on recall and precision and is the fastest on DirectML
  (12.4 ms) but exceeds the 33.3 ms CPU budget (64 ms).
- Only YuNet (27.3 ms) and SCRFD-500m (32.0 ms) meet the CPU-only budget; of the
  two, SCRFD-500m has much higher precision and better recall at 0.30 but lower
  small-face recall at 0.50 — the operating point matters.
- SCRFD precision is far above YuNet's at matched confidence (fewer false blurs).

Records: `artifacts/benchmarks/projectblur_widerface_{yunet,scrfd_det_500m,scrfd_det_2.5g,scrfd_det_10g}_edge640_full.json`.

### Recall vs input resolution (SCRFD-2.5g)

SCRFD pads every frame to its square inference size, so that size — not the
pipeline's max-edge — is the knob that trades recall for speed. Full WIDER val,
SCRFD-2.5g, `--model-input-size` swept; Tier B latency from the raw-ORT speed
harness:

| Input | CPU FPS | DirectML FPS | Recall@0.3 | Small@0.3 | Recall@0.5 | Small@0.5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 320 | 82 | 119 | 0.321 | 0.093 | 0.244 | 0.033 |
| 480 | 40 | 125 | 0.457 | 0.256 | 0.353 | 0.136 |
| 640 | 17 | 99 | 0.569 | 0.408 | 0.442 | 0.249 |

Small-face recall is highly sensitive to input size (0.093 -> 0.408 at
confidence 0.30 as input grows 320 -> 640). This sets the per-tier default: the
CPU-only baseline uses input 480 (40 FPS, the largest size that clears 30 FPS on
Tier B; 320 collapses recall, 640 is only 17 FPS), and the DirectML/GPU path uses
input 640 (99 FPS) for best recall. The model is unchanged; only its input size
scales with the execution provider, realising `DEC-011`'s "lightweight by
baseline, accuracy on GPU".

Records: `artifacts/benchmarks/projectblur_widerface_scrfd_det_2.5g_in{320,480,640}_full.json`.

### Results

**Selection: SCRFD-2.5g** was chosen as the single production detector (recorded
in `DEC-011`), because it beats YuNet on recall and precision at every operating
point and is the fastest candidate on DirectML (12.4 ms), while SCRFD-10g needs a
GPU (236 ms CPU) and SCRFD-500m has weaker small-face recall than YuNet at
confidence 0.50. RetinaFace was not evaluated (no ONNX decode adapter; ResNet50
fails the CPU budget at 855 ms and SCRFD supersedes RetinaFace-MobileNet).

Still outstanding: a recall-versus-resolution sweep to set the CPU-baseline
default resolution/interval for SCRFD-2.5g (it is ~64 ms / ~15 FPS on the Tier B
CPU at 640 px), the Tier A/C hardware matrix, and official WIDER Easy/Medium/Hard
AP. Detection accuracy is size-stratified recall, not the official metric.

### Interpretation

Not yet measured.

### Conclusion

Need more testing.

### Artifacts

- Reproducible speed script: `benchmarks/retinaface_backend_benchmark.py`
  (to be extended for ORT execution providers and the new backends)
- Accuracy harness: To be created (WIDER FACE, privacy-safe aggregate output)
- Result files: `artifacts/benchmarks/` (planned)
- Chart path: `artifacts/charts/` (planned) — recall-versus-latency Pareto and
  recall-versus-resolution curves
- Log path: To be confirmed; logs must contain no identity or biometric data

## EXP-007 — Virtual-camera (OBS) frame-rate audit and pacing fixes

- Date: 2026-09-28
- Status: Completed for synthetic inputs; real camera/screen trials pending
- Related modules: `src/projectblur/pipeline/virtual_camera.py`,
  `benchmarks/virtual_camera_fps_benchmark.py`
- Related records: `EXP-005` (earlier 15.6 ms `Sleep` finding), `DEC-009`,
  `DEC-011`
- Inputs: synthetic 1920x1080 frames at 30 FPS (moving bar over noise), real
  SCRFD-2.5g detection, synthetic face boxes appended for anonymization cost. No
  camera, screen, or face image was captured or stored.
- Machine: Intel Family 6 Model 158 (8 logical CPUs), Windows 11, Python 3.13.14,
  onnxruntime 1.24.4 (DirectML available), pyvirtualcam 0.15.0 to the OBS
  Virtual Camera, 1280x720 output at a 30 FPS target.

### Objective

Measure how much of the 30 FPS target reaches a virtual-camera consumer such as
OBS, find where frame rate is lost, and fix the losses that do not change
privacy behaviour.

### Method

`virtual_camera_fps_benchmark.py` runs the production publisher for 15 s after a
3 s warm-up and reports unique (newly anonymized) FPS, send FPS and interval,
per-frame processing time, dropped source frames, and process CPU. Stage costs
were timed separately. A consumer check read the OBS Virtual Camera with
`ffmpeg -f dshow` for 10 s and counted frames whose content changed.

### Results

Stage costs (720p output): SCRFD CPU 480 px 36.1 ms, CPU 640 px 72.4 ms,
DirectML 640 px 17.3 ms; fit 1080p->720p 4.7 ms; Gaussian (kernel 45) 10.2 ms
with one 200 px face vs pixelate 2.3 ms and solid 1.9 ms (each including a
1.1 ms full-frame copy); pyvirtualcam BGR send 4.6-5.1 ms per call; SFace
align+embed 26.5 ms per face (p95 63.6 ms). `Event.wait(2 ms)` took 15.4 ms and
`time.sleep(2 ms)` took 2.5 ms.

Unique FPS delivered to the OBS Virtual Camera (send FPS in brackets):

| Configuration | Before | Pacing fix | + NV12 sink |
| --- | --- | --- | --- |
| No detection, null sink | 21.5 (21.5) | 29.9 (30.0) | — |
| No detection, OBS sink | 21.5 (21.5) | 28.9 (30.0) | 29.9 (30.0) |
| CPU, Gaussian, 1 face | 18.1 (21.3) | 21.2 (30.1) | 21.3 (30.0) |
| CPU, pixelate, 1 face | 20.9 (21.5) | 20.7 (30.1) | 20.9 (30.0) |
| CPU, Gaussian, 1 face, interval 2 | — | — | 23.0 (30.0) |
| DirectML, Gaussian, 1 face | 21.0 (21.5) | 28.0 (30.0) | 29.9 (30.0) |
| DirectML, pixelate, 1 face | 21.5 (21.5) | 29.7 (30.0) | 29.1 (30.0) |

Before the fix the send interval was 46.4 ms in every configuration (three
15.5 ms timer ticks); after it, 33.3 ms mean. Mean send cost fell from about
5-6 ms to about 2.6 ms with NV12. The ffmpeg consumer received 301 frames in
10 s (30.1 FPS); content changed at 29.7 FPS (DirectML, Gaussian) and 16.4 FPS
(CPU, Gaussian, with the consumer itself loading the CPU). Colours read back
through the NV12 path differed from the BGR path by 0.8 on average and at most
5 of 255.

Disabling ONNX Runtime thread spinning in the pipeline kept 21.4 unique FPS and
cut process CPU from 4.49 to 3.51 cores, but in a standalone loop with 15 ms
gaps it raised detection latency from 31.3 to 40.8 ms. It was not adopted.

### Interpretation

- The dominant loss was not detection: `Event.wait` rounds timeouts up to the
  Windows timer tick, which capped every configuration at 21.5 FPS.
- With pacing fixed, DirectML reaches the 30 FPS target. CPU-only output is
  bound by SCRFD (36 ms) plus fit and anonymization (about 47 ms per frame under
  contention), about 21 FPS, and lower when OBS competes for CPU.
- Detection interval 2 helps only to 23 FPS because detection still runs
  synchronously in the frame path.
- With the whitelist on and no decision cache (the Stream tab default), each
  visible face adds about 26 ms per detection frame; this was measured per stage,
  not end to end.

### Conclusion

Adopted: deadline pacing with `time.sleep`, Condition hand-off from capture to
processing, and an NV12 sink with one conversion per new frame. Remaining CPU
levers are recorded as proposals in the 2026-09-28 development log entry.

### Artifacts

- Script: `benchmarks/virtual_camera_fps_benchmark.py`
- Records: `artifacts/benchmarks/projectblur_vcam_fps_{base,fix1,fix2}-*_20260928T*.json`

## EXP-008 — Virtual-camera consumer compatibility beyond OBS

- Date: 2026-09-28
- Status: Completed for the capture paths testable on the development machine;
  named third-party applications not tested
- Related decision: `DEC-009`
- Inputs: synthetic frames published by `benchmarks/virtual_camera_fps_benchmark.py`
  (`--provider none --sink obs`), 1280x720 at 30 FPS. No physical camera was
  opened: browsers requested the OBS device by exact `deviceId`.
- Machine: as `EXP-007`; OBS Studio 32.2.2 installed (not running), Windows
  Camera app present, Discord 1.0.9259 installed.

### Objective

Confirm which kinds of applications, other than OBS Studio, can receive the
ProjectBlur output through the OBS virtual camera.

### Method

- DirectShow: `ffmpeg -f dshow -list_devices` and a 10 s `ffmpeg -f dshow`
  read; two `ffmpeg` readers at the same time for 8 s.
- Windows Runtime / Media Foundation: `DeviceInformation.FindAllAsync(
  DeviceClass.VideoCapture)` from Windows PowerShell 5.1, which lists what the
  Windows Camera app and other WinRT applications can see.
- Chromium: headless Microsoft Edge and Google Chrome driven over the DevTools
  protocol; camera permission granted to a local test origin with
  `Browser.grantPermissions`, then `enumerateDevices` and `getUserMedia` with the
  OBS device's exact `deviceId`, counting `requestVideoFrameCallback` frames for
  5 s.

### Results

| Capture path | Lists "OBS Virtual Camera" | Frames received |
| --- | --- | --- |
| DirectShow (`ffmpeg`) | Yes | 30.1 FPS (301 frames / 10 s) |
| DirectShow, two readers at once | Yes | 30.1 FPS each (241 frames / 8 s) |
| Microsoft Edge (headless) | Yes | 28.8 FPS delivered, 27.2 distinct; 1280x720 @ 30 |
| Google Chrome (headless) | Yes | 29.8 FPS delivered, 27.6 distinct; 1280x720 @ 30 |
| Windows Runtime / Media Foundation | **No** (only the physical webcam listed) | — |

The producer published 28.9 unique FPS during the browser runs.

### Interpretation

- Applications that capture through DirectShow (OBS-type broadcasters such as
  Streamlabs, XSplit, vMix; Zoom) or through Chromium (Chrome, Edge, Electron
  apps such as Discord, WebView2 apps such as new Teams, and web meetings in
  those browsers) should receive the stream. This is inferred from the capture
  path; those applications were not run.
- Applications limited to Windows Runtime / Media Foundation enumeration, such as
  the Windows Camera app, cannot see the device. The retired native Media
  Foundation camera (`DEC-006`) was the only ProjectBlur path that covered them.
- Several consumers can read at once; there is still one producer.
- Starting OBS Studio's own virtual camera while ProjectBlur publishes was not
  tested.

### Conclusion

Compatibility beyond OBS is confirmed for DirectShow and Chromium consumers and
ruled out for Media Foundation-only consumers. README and the Stream tab state
this.

### Artifacts

- Scripts: `benchmarks/virtual_camera_fps_benchmark.py`; the ffmpeg, WinRT, and
  DevTools probes were one-off commands recorded in the 2026-09-28 development
  log entry.

