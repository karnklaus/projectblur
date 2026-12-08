# ProjectBlur Development Log

Append significant work in chronological order. Preserve previous entries;
factual corrections must be recorded explicitly.

## 2026-07-13 — Establish RetinaFace detection baseline

### Objective

Integrate RetinaFace as an external dependency without copying upstream source
into ProjectBlur.

### Work Completed

- Added the detection package and `RetinaFaceDetector` adapter.
- Added result normalization, validation, confidence filtering, and missing
  dependency handling.
- Added a command-line example and mocked unit tests.
- Added dependency and upstream attribution documentation.

### Key Decisions

- Kept external code behind a ProjectBlur-owned adapter.
- Used mocked inference so unit tests require no network, weights, or GPU.

### Validation

- `python -m unittest discover -s tests/detection -p "test_*.py" -v`: nine
  tests passed.
- `python -m compileall src examples tests`: passed.

### Result

The adapter baseline is implemented. Real model compatibility, package version,
accuracy, and performance have not been validated.

### Next Step

Pin and validate the package in a project virtual environment, then compare the
detector against a CPU-oriented candidate with reproducible inputs.

## 2026-07-13 — Add agent context and development-history system

### Objective

Make project state, architecture status, research, decisions, experiments, and
presentation evidence maintainable inside the repository.

### Work Completed

- Added project context, architecture, coding, testing, research, and task
  documentation.
- Added decision, experiment, milestone, development-log, and presentation
  records.
- Added safe artifact directories for reproducible, non-sensitive outputs.
- Added rules for evidence-driven architecture evolution.

### Key Decisions

- Separated implemented facts from planned or evaluated designs.
- Required presentation claims to trace to repository evidence.
- Preserved architecture flexibility through append-only decision history.

### Validation

- Unit and syntax validation commands are recorded in `docs/TESTING.md`.
- Documentation paths and machine-specific path restrictions were checked.

### Result

The documentation system is ready for future factual entries. No benchmark or
real-model performance result has been claimed.

### Next Step

Run the planned detector baseline experiment and record measured results.

## 2026-07-13 — Review SIFT face-recognition research

### Objective

Assess whether the local SIFT paper can inform ProjectBlur recognition and
whitelist experiments.

### Work Completed

- Added a structured local research summary with bibliographic information,
  reported findings, ProjectBlur relevance, limitations, and privacy risks.
- Linked the paper from the research index.
- Added a planned, reproducible SIFT-versus-embedding experiment.

### Key Decisions

- Kept SIFT `Under evaluation`; it is not part of current architecture.
- Prioritized false authorization as a privacy-critical experiment metric.
- Did not transfer historical paper results into ProjectBlur performance claims.

### Validation

- Verified the DOI and abstract-level metadata against an online publication
  record.
- Confirmed that all implementation and benchmark fields remain unmeasured.

### Result

The research can now be reviewed without reopening the PDF, while limitations
of the available review and lack of ProjectBlur benchmarks remain explicit.

### Next Step

Define authorized inputs and a modern embedding baseline before implementing
the experiment.

## 2026-07-13 — Add RetinaFace browser-input web prototype

### Objective

Demonstrate a privacy-first path from an uploaded image, camera, or shared
screen to RetinaFace detection and Gaussian face anonymization.

### Work Completed

- Added reusable, padded Gaussian face blurring with clipped bounding boxes.
- Added bounded in-memory image decoding, mocked detection, and JPEG encoding.
- Added a FastAPI endpoint and responsive single-page browser interface with
  image upload, permission-gated camera capture, and screen sharing.
- Added sequential frame processing, capture resizing, explicit source stop,
  and automatic handling when browser screen sharing ends.
- Disabled RetinaFace's automatic 1024-pixel input upscaling for the web path,
  added 480/640/960 live modes, and displayed measured pipeline FPS.
- Added anonymization and web-processing unit tests.
- Added FastAPI, OpenCV, multipart, Uvicorn, and TensorFlow Keras compatibility
  dependencies.

### Key Decisions

- Blurred every detection because whitelist recognition is not implemented.
- Kept image and captured-frame processing in memory with no intentional
  persistence, and never requested audio capture.
- Used sequential requests to prevent a slow RetinaFace inference backlog.
- Serialized inference in the prototype until backend concurrency is tested.
- Used a static browser client instead of adding the planned React build now.

### Validation

- Twenty-four offline unit tests passed in the project virtual environment.
- `python -m compileall src tests examples` passed.
- FastAPI application import passed.
- Local `/` and `/health` HTTP smoke checks returned status 200.
- Installed environment included `retina-face 0.0.18` and `tf-keras 2.21.0`.
- A local CPU microbenchmark using synthetic blank frames and a warm model took
  21.016 seconds for the previous 960x540 frame with upstream upscaling and
  0.697 seconds for a 640x360 frame without upscaling. This measures inference
  latency only and is not face-detection accuracy or production FPS evidence.
- The real web processing function successfully processed a synthetic 640x360
  JPEG through RetinaFace in 3.475 seconds on its first call, including model
  initialization, and confirmed that upscaling was disabled.

### Result

The upload, camera, and screen-source interface and offline blur pipeline are
implemented. Real RetinaFace inference and browser permission flows were not
run because no authorized face source was supplied, so actual model download,
detection quality, preview latency, and end-to-end face output remain
unverified.

### Next Step

Manually test authorized upload, camera, and screen inputs; record model and
latency observations; and pin compatible dependency versions before designing
the production video path.

## 2026-07-14 — Add and benchmark the OpenVINO RetinaFace backend

### Objective

Preserve the slow TensorFlow result as research evidence and evaluate an
official Open Model Zoo RetinaFace model through OpenVINO.

### Work Completed

- Added detailed TensorFlow and OpenVINO research notes plus machine-readable
  benchmark artifacts.
- Downloaded and converted the official `retinaface-resnet50-pytorch` checkpoint
  to local FP16 OpenVINO IR with recorded hashes.
- Added a separate OpenVINO adapter with fixed model-schema validation,
  preprocessing, anchor decoding, landmarks, NMS, and ProjectBlur normalization.
- Moved the detection schema out of the TensorFlow adapter and made backend
  imports lazy.
- Added a reproducible synthetic backend benchmark and local model-preparation
  script.
- Configured the web prototype to use OpenVINO AUTO by default while retaining
  an explicit TensorFlow fallback.

### Key Decisions

- Did not commit or redistribute model weights.
- Kept the deprecated conversion tools in a separate ignored environment.
- Selected OpenVINO only for continued prototype evaluation; accuracy and
  production selection remain open.
- Did not assume Intel GPU was faster after measurements showed otherwise.

### Validation

- Thirty-three offline unit tests passed.
- The generated IR has input `data` at `1x3x640x640` and the three expected
  outputs at `1x16800x4`, `1x16800x2`, and `1x16800x10`.
- OpenVINO AUTO averaged 6.09 FPS with P95 0.1718 seconds over 30 synthetic
  iterations after three warm-ups.
- TensorFlow averaged 1.47 FPS under the matching corrected 640x360 policy.
- Explicit Intel GPU averaged 1.31 FPS and was slower than AUTO/CPU.
- The complete in-process web function averaged about 5.14 FPS in a separate
  ten-call synthetic check.

### Result

OpenVINO is the current faster web prototype trial backend. No real-face
accuracy, false-negative, browser-permission, or small-face result is claimed.

### Next Step

Use an explicitly authorized face set to compare detection agreement and
privacy-critical misses, then add tracking to bridge detector updates safely.

## 2026-07-14 â€” Add and benchmark the experimental YuNet CPU adapter

### Objective

Test whether a lightweight per-frame detector can fit the 33.3 ms budget for a
30 FPS browser prototype without first introducing detector skipping.

### Work Completed

- Added a ProjectBlur-owned `YuNetDetector` around OpenCV `FaceDetectorYN` with
  validated settings, input handling, bounding boxes, five landmarks, and the
  shared detection schema.
- Added an explicit `PROJECTBLUR_DETECTOR=yunet` web option while retaining
  OpenVINO RetinaFace as the default.
- Added decode, detection, blur, encode, and total server-stage timers plus
  response headers and live status feedback.
- Added a hash-verifying preparation script for the official dynamic-input
  OpenCV 5.x YuNet model; weights remain local and ignored.
- Extended the reproducible benchmark for YuNet adapter and complete-pipeline
  modes at arbitrary synthetic resolutions.
- Added offline adapter and web timing tests, model provenance, a detailed
  experiment record, and a machine-readable artifact.

### Key Decisions

- Used `face_detection_yunet_2026may.onnx` after current upstream documentation
  identified it as the OpenCV 5.x dynamic-input model.
- Preserved the preliminary 2023 model measurement as diagnostic evidence but
  did not select it as the experiment artifact.
- Did not switch the default detector because no authorized face comparison
  exists.
- Did not implement JSON/canvas transport because the existing local HTTP path
  passed the synthetic 30 FPS latency budget; browser evidence comes next.

### Validation

- Forty offline unit tests passed.
- Syntax compilation passed for `src`, `examples`, `benchmarks`, and `tests`.
- `pip check` reported no broken requirements.
- The model preparation script verified 229,738 bytes and SHA-256
  `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0`.
- At 640x360, YuNet adapter mean/P95 were 5.40/6.12 ms and complete-function
  mean/P95 were 6.11/6.92 ms over 30 zero-face calls after three warm-ups.
- A separate local Uvicorn/curl run averaged 8.40 ms with P95 9.20 ms over 30
  sequential requests and returned the expected timing headers.

### Result

YuNet passes the provisional synthetic adapter and server latency gates. This
is not browser FPS or accuracy evidence, and the runtime emitted an OpenCV
new-graph-engine target warning that remains recorded for follow-up.

### Next Step

Run an explicitly authorized 300-frame browser camera or screen test at 640 px.
Record output FPS, detection/server milliseconds, face count, missed faces,
source type, and resolution. Change transport only if that controlled run misses
30 FPS.

## 2026-07-14 â€” Record YuNet screen-share performance observations

### Result

A manual online-video screen-share session confirmed the `opencv-yunet` backend
and continued beyond 4,800 processed iterations. Spot readings at frames 2511,
3670, and 4815 reported 86.2, 74.1, and 78.7 pipeline FPS. Detection ranged from
5.5 to 6.9 ms and server processing from 7.5 to 10.2 ms.

The browser performance gate passes provisionally, so transport replacement is
not currently justified. Accuracy remains pending because visible-face ground
truth, missed/unblurred frames, exact capture setting, browser, and resource use
were not recorded; the zero-face observation at frame 2511 is therefore
unclassified.

## 2026-07-14 - Add automatic browser performance recording

### Objective

Capture short lag spikes and reproducible full-run statistics that cannot be
read reliably from a rapidly changing latest-frame status line.

### Work Completed

- Expanded live timing to cover capture/JPEG, request/response, server work,
  returned-image decode, and one animation-frame boundary.
- Added automatic bounded per-iteration recording for camera and screen sources.
- Added rolling 300-sample and final-run summaries with P95/P99, below-30-FPS
  counts, detector/server P95, zero-face counts, and the 20 slowest frames.
- Added explicit JSON export and reset controls. Metrics remain in browser
  memory and contain no frames, identity data, URLs, or video titles.
- Documented the export schema, interpretation limits, privacy boundary, and
  manual validation procedure.

### Result

The next YuNet browser run can be analyzed from every retained iteration rather
than three manually copied status readings. Because the timing boundary changed,
new exports must be treated as a separate, better-defined follow-up measurement.

## 2026-07-14 - Analyze the first metrics export and remove blocking presentation timing

### Evidence

The first automatic YuNet screen-share export contained 7,898 samples over
219.614 seconds at 640x386. It measured 36.01 FPS overall, 24.2 ms median, 30.2
ms P95, and 36.6 ms P99. Detector/server P95 were 7.215/9.706 ms, and no
iteration over 50 ms was request/server dominated.

Five animation-frame waits consumed 35.592 seconds, including one 26.011 second
wait. Fifteen of the 20 iterations over 50 ms were instead dominated by browser
capture/JPEG. The evidence identifies browser scheduling and capture as the
stall sources; it does not identify a YuNet or server bottleneck.

### Work Completed

- Recorded a derived, privacy-safe result and source-export SHA-256 in the
  existing YuNet benchmark artifact while keeping the 2.65 MB raw export local.
- Advanced browser metrics to schema v2 and removed the blocking
  `requestAnimationFrame` wait from the sequential processing loop.
- Added non-blocking presentation observations, document-visibility events,
  per-sample visibility state, 30-sample warm-up markers, capture-stall markers,
  browser-stage P95 values, and a steady-state summary.
- Updated experiment, architecture, testing, and metric-definition records.

### Remaining Risk

Browsers may still throttle capture or JavaScript in background tabs. The next
manual run must intentionally include a visibility transition and separately
record authorized visible-face ground truth, blur misses/flicker, CPU, and RAM.

## 2026-07-14 - Validate non-blocking metrics during visibility changes

Two schema v2 screen-share sessions recorded 7,425 combined samples. Overall
throughput was 46.986 FPS with 25.9 ms P95. The visible subset achieved 50.324
FPS with 23.9 ms P95. A presentation callback was delayed 3.427 seconds across
a visibility transition but did not block `pipeline_ms`, validating the schema
v2 instrumentation change.

The intentional hidden periods exposed a platform limitation rather than a
server bottleneck. Eight consecutive capture/JPEG iterations took about one
second each during the longest hidden interval, and ten of 16 capture stalls
were hidden. Detector/server P95 remained below 8.4/11.0 ms. The derived result
and source SHA-256 were added to the YuNet benchmark artifact; the 4.72 MB raw
export remains local.

Visible-tab performance now passes with automatic percentile evidence. Face
accuracy, browser version, CPU, RAM, and reliable background execution remain
open requirements.

## 2026-07-15 - Make YuNet the web prototype default

Changed the unset-environment web backend from OpenVINO RetinaFace to YuNet for
prototype responsiveness, based on the recorded EXP-004 browser performance.
OpenVINO remains an explicit `PROJECTBLUR_DETECTOR=openvino` rollback. Updated
startup guidance, configuration examples, architecture/status records, and
offline tests. This does not resolve the pending accuracy or privacy-critical
face-miss evaluation and does not select a production detector.

## 2026-07-15 - Remove browser image upload

Removed the image file picker and its upload-only JavaScript from the browser
interface. Camera and screen sharing continue to send in-memory JPEG frames
through the existing `/api/blur` processing endpoint, which remains available
as an internal prototype boundary and retains its offline tests.

## 2026-07-16 - Simplify the browser preview interface

Reorganized the browser prototype around its primary task: choosing a live
source and viewing the anonymized result. Preview settings and performance
metrics now use secondary disclosure, while privacy state, source controls,
live status, and responsive output remain immediately visible. The processing
API, sequential capture loop, metric schema, and privacy boundary are unchanged.

Adjusted the active preview layout after wide shared-screen sources rendered
too small in the two-column comparison. The anonymized output now uses the full
preview stage on desktop, with the original source shown as a small comparison
inset; narrow layouts keep both views stacked with the anonymized result first.

Replaced the simultaneous comparison with an accessible Original/Anonymized
view switch so only one preview is composed at a time. Anonymized remains the
default, and capture, processing, metrics, and source lifetime are unchanged.

## 2026-07-16 - Start the Windows 11 virtual-camera architecture

Accepted a ProjectBlur-owned Media Foundation virtual camera for Windows 11,
with physical-camera and screen-capture inputs and no OBS dependency. Added a
full-resolution frame processor that detects on a reduced copy and scales face
coordinates back before blurring source-resolution pixels. Added a versioned,
latest-only BGRA shared-memory contract, matching native header, and native
Windows mapping reader. A synthetic 4x3 BGRA frame crossed the Python/native
boundary with matching sequence, dimensions, and payload size.

Installed Microsoft Visual C++ Build Tools 19.44, Windows SDK 10.0.26100, and
NuGet CLI as development tools. The official Microsoft Virtual Camera sample
at the recorded commit built successfully outside the repository and is used
only as an attributed reference. Seven new offline tests and a native layout
check pass. The ProjectBlur Media Foundation source, registrar, capture
adapters, installer, fail-closed policy, and application tests remain pending;
no ProjectBlur virtual-camera device has been registered.

## 2026-07-16 - Preserve source resolution in the live browser preview

Replaced the live returned-JPEG flow with a detection-only browser path. The
client now freezes each camera or screen frame at source dimensions, produces a
separate reduced JPEG for `/api/detect`, scales returned face boxes, and applies
blur to a source-resolution output canvas. Pixels outside blurred regions no
longer pass through the server output JPEG encoder. `/api/blur` remains intact
for backward-compatible in-memory image/frame processing.

Advanced browser metrics to schema v3, replacing returned-image `decode_ms`
with source-resolution `render_ms`. Added processing and route tests for
detection-only responses and verified the client script parses. Authorized
camera/screen visual comparison and schema v3 performance data remain pending;
this change does not implement the Media Foundation virtual camera.

## 2026-07-16 - Implement and measure the Windows virtual-camera prototype

### Objective

Create a ProjectBlur-owned Windows 11 virtual output without OBS or a kernel
driver and measure how much the output transport changes FPS.

### Work Completed

- Adapted the selected MIT-licensed Microsoft SimpleMediaSource base behind
  ProjectBlur identifiers and attribution; no external repository was vendored.
- Added 720p/1080p NV12/RGB32 output, versioned BGRA shared-memory input,
  sample metadata, fail-black missing/stale/wrong-size handling, and
  high-resolution frame pacing.
- Added a control executable for COM probing, install/start/stop/status/remove,
  source-reader benchmarking, and current-user camera registration.
- Recorded `DEC-008` after actual Frame Server failures proved that the COM
  CLSID must be machine-visible and the service-readable DLL must live under
  Program Files, while camera access remains current-user scoped.
- Added build/install/remove scripts, a Windows least-access Python mapping
  opener, selective third-party notices, and privacy-safe JSON benchmarks.

### Validation

- Fifty-four offline Python unit tests and syntax compilation passed.
- Both x64 Release projects built with Visual C++ 19.44 and Windows SDK
  10.0.26100; the direct COM probe returned one stream.
- `ProjectBlur Camera (Windows Virtual Camera)` enumerated through Media
  Foundation and the no-publisher path delivered black fallback at 30.33 FPS.
- Repeated 10-second 720p and 1080p runs each delivered 301 unique samples at
  30.1 FPS with zero missing, duplicate, or fallback frames.
- The 720p publisher averaged 0.307 ms and 1080p averaged 0.734 ms per frame.
  Applied serially to the user's earlier 45.1 FPS log, these estimate 1.37% and
  3.20% reductions, not integrated detector measurements.

### Remaining Work

Desktop physical-camera and Windows Graphics Capture ingestion, browser/native
orchestration, CPU/RAM measurement, authorized-face safety trials, detector
failure policy, target-application compatibility, release signing, and removal
verification remain required. The browser preview does not feed the camera.

## 2026-07-17 - Preserve every CLI performance run for paper analysis

Added shared benchmark-recording utilities that attach a microsecond UTC run
ID, runtime and package versions, processor/OS metadata, Git revision and dirty
state, and portable local-model hashes. Successful detector and virtual-camera
benchmarks now save a unique JSON artifact automatically and reject an existing
explicit output path rather than overwrite earlier evidence.

Preserved the user's latest 640x360, three-warm-up, 30-iteration YuNet,
OpenVINO, and TensorFlow console results in
`artifacts/benchmarks/detector_latency_repeat_2026-07-17_console.json`. Updated
testing, metrics, experiment, milestone, task, context, README, and presentation
records with the repeated values and paper-use limitations. Synthetic
all-black latency remains separate from authorized accuracy, browser, resource,
and integrated virtual-camera evidence.

Validated persistence with a second standard 3-warm-up/30-iteration run of all
three adapters. The automatically saved raw records measured 194.919 FPS for
YuNet, 6.202 FPS for OpenVINO AUTO, and 1.725 FPS for TensorFlow CPU. Their
fixed sequential order and missing thermal/resource controls are recorded in
`EXP-003`; they are evidence of recording plus raw latency observations, not a
formal multi-run paper statistic.

Also ran the installed 720p/30 FPS virtual-camera benchmark for 10 seconds. Its
automatic JSON record contains 301 unique delivered samples at 30.1 FPS with
zero unobserved, duplicate, or fallback samples, plus environment, Git, and DLL
hash provenance. This confirms the shared recorder on both CLI benchmark
families; integrated capture, detection, and anonymization remain unmeasured.

## 2026-08-25 — Publish anonymized live capture into the virtual camera

### Objective

Turn the registered ProjectBlur virtual camera from a synthetic-only sink into
a real anonymization publisher so an operator can share an anonymized camera or
screen through OBS to a live destination such as YouTube. Before this work the
camera showed black because no process wrote frames into the shared mapping.

### Work Completed

- Added `projectblur.ingestion` with a shared `FrameSource` contract, an OpenCV
  `CameraSource` (Media Foundation backend, measured ~3x faster than DirectShow
  for the same device), and an `mss`-backed `ScreenSource` (MIT licence, adapted
  behind a ProjectBlur-owned class).
- Added `projectblur.pipeline.virtual_camera`: a background latest-frame capture
  thread, aspect-preserving `fit_to_output` to the two native sizes, BGRA
  conversion, a stall-refresh republisher, and `publish_anonymized_stream`.
- Extended `anonymize_high_resolution_frame` with the shared `method`,
  `pixel_blocks`, and `fill_color` options through `anonymize_faces`, keeping
  the Gaussian default and prior signature backward compatible.
- Added the `projectblur.virtual_camera_cli` operator entry point.
- Fixed MSBuild discovery in `scripts/build_virtual_camera.ps1` for Visual
  Studio Community, which does not always report `Microsoft.Component.MSBuild`.
- Added `mss` to `requirements.txt`.

### Key Decisions

- The Python CLI, not the browser page, publishes to the camera. The browser
  path would re-encode and upload full-resolution frames per tick, discarding
  the source-resolution privacy property and the frame-rate work already done.
- Capture runs on its own thread and keeps only the newest frame, matching the
  latest-only transport and overlapping capture cost with inference.
- Output is fit to exactly 1280x720 or 1920x1080 because the native source
  emits black for any other size. A 4:3 camera is letterboxed, not stretched.
- The publisher attaches to the mapping the native source creates when a
  consumer opens the camera; it does not create the mapping, because a
  Python-created mapping would lack the Frame Server security descriptor.

### Validation

- `python -m unittest discover -s tests`: 85 tests passed, including 11 new
  `tests/pipeline/test_virtual_camera.py` cases. Updated `tests/web/test_app.py`
  assertions that referenced canvas identifiers renamed by the earlier
  frame-rate work.
- `python -m compileall src examples tests`: passed.
- Built and installed the native camera; `status` and `probe-source` confirmed
  one registered source with one stream.
- Ran the publisher against the live mapping and independently read it back with
  `FrameSubscriber`: 28 distinct 1280x720 frames, ~42.8% non-black pixels —
  real anonymized content, not a black frame.
- Measured ~18 FPS screen publishing at 1280x720 with YuNet. Profiling attributes
  the ceiling to GDI screen capture (~33 ms per 1080p grab), not inference
  (process-only ceiling ~28 FPS).

### Remaining Work

The ~18 FPS screen ceiling needs a GPU Windows Graphics Capture path for 30 FPS.
Authorized-face recall, CPU/RAM cost, target-application compatibility
(OBS/Zoom/Meet/Teams), fail-closed capture/detector policy, release signing, and
a formal `EXP-005` benchmark remain required. The DLL is unsigned.

## 2026-08-26 — Bring the whitelist domain package into this repo

### Objective

Add ProjectBlur's intended whitelist policy — keep authorized, enrolled faces
visible and anonymize everyone else — as a self-contained domain module ported
from the sibling `projectblur` repository, without touching the web or
virtual-camera paths yet.

### Work Completed

- Added `src/projectblur/whitelist/`: `schema.py` (identity, entry, person, and
  fail-closed decision types), `alignment.py` (detector-agnostic face-box rows
  and embedding normalization), `embedding.py` (`SFaceEmbedder` over OpenCV
  `FaceRecognizerSF`), `store.py` (`JsonWhitelistStore`, embeddings-only local
  JSON with atomic writes), and `matcher.py` (`enroll_face`, `decide_faces`,
  `detections_to_anonymize`).
- Added `tests/whitelist/` (57 tests, all mocked; no network, weights, or GPU).
- Added `scripts/prepare_sface.ps1` to fetch and hash-verify the OpenCV Zoo
  SFace model, and documented it in `README.md`.
- Updated `ARCHITECTURE.md`: replaced the "no whitelist" statements with a
  Whitelist Enrollment and Matching section and marked it a standalone module
  not yet wired into the web or virtual-camera paths.

### Key Decisions

- Ported the package verbatim: the detection `schema.py` is byte-identical
  between the two repos, so `alignment.py`'s landmark contract needed no change.
- Kept scope to the domain package, its tests, and the model-prep script. The
  sibling repo's web/video whitelist endpoints were not brought over because
  this repo's web layer has diverged and wiring is a separate, testable task.
- The store depends on neither OpenCV nor an embedding framework, so it stays
  testable with synthetic vectors and cannot acquire an image-writing path.

### Validation

- `python -m unittest discover -s tests`: 142 tests passed (85 prior + 57 new).
- `python -m compileall src examples tests`: passed.
- Copied and SHA-256-verified the SFace model, then confirmed the real embedder
  loads and returns a 128-dim L2-normalized vector, and that an enroll→decide
  round-trip on the same image reports `authorized=True reason=matched`.
- Confirmed fail-closed behavior with a fake embedder: an empty store, an
  unenrolled face, and unusable landmarks all resolve to anonymize.

### Remaining Work

The whitelist is not called by any capture path yet. Wiring it into the
virtual-camera pipeline and web API, and measuring false-authorization and
false-rejection rates to calibrate the threshold on authorized faces, remain
required before any privacy claim rests on this stage. Two random-noise images
can match because they are not real faces; discrimination must be validated on
authorized face inputs.

## 2026-08-26 — Wire the whitelist into the web page as a separate tab

### Objective

Make the whitelist usable from the browser: a separate, selectable Whitelist
menu for enrolling and managing people, and an opt-in on the live view that
keeps enrolled faces visible while still blurring everyone else.

### Work Completed

- Backend (`web/app.py`, `web/processing.py`): added whitelist dependency
  injection (`get_embedder`, `get_whitelist_store`, `get_whitelist_policy`) and
  env vars (`PROJECTBLUR_SFACE_MODEL`, `PROJECTBLUR_WHITELIST_PATH`,
  `PROJECTBLUR_WHITELIST_THRESHOLD`). Added CRUD endpoints
  `GET`/`POST`/`PATCH`/`DELETE /api/whitelist`. Extended `/api/detect` with an
  optional `whitelist_enabled` flag that returns an `authorized` flag per box
  plus `faces_authorized` and `whitelist_status`. Added `WhitelistPolicy` and
  `enroll_image_bytes` to `processing.py`.
- Frontend (`web/static/index.html`): added a Live/Whitelist tab bar, a
  Whitelist view with an enrolment form (name, note, consent date, reference
  photo) and a people table (photo count, note, visible flag, suspend/enable
  and remove actions), and a "Keep enrolled faces visible" toggle on the live
  controls. The live render skips boxes the server marked authorized. Table
  values are HTML-escaped.
- Docs: updated `ARCHITECTURE.md`, `.env.example`, and added web whitelist tests.

### Key Decisions

- Extended this repo's existing index.html rather than importing the sibling
  repo's redesigned page, which would have discarded the frame-rate work and the
  coordinate-only `/api/detect` live path. The sibling repo blurs server-side in
  `/api/blur`; here the browser blurs, so the whitelist result travels as a
  per-box `authorized` flag instead.
- The live toggle is off by default: no recognition cost and no behavior change
  unless an operator opts in. Any whitelist failure still blurs the face.

### Validation

- `python -m unittest discover -s tests`: 149 tests passed (7 new web tests).
- `python -m compileall src examples tests`: passed.
- Ran the server and drove the page in a browser: the Whitelist tab shows and
  hides correctly, the people table renders counts/suspend/remove and a badge,
  a malicious label is HTML-escaped with no node injected, a synthetic
  reference photo is rejected with "No face was detected", and in the live
  render an `authorized` box is left sharp while an unauthorized box is blurred.

### Remaining Work

The virtual-camera pipeline still ignores the whitelist. Per-frame embedding
adds latency to the live path when the toggle is on; its cost is unmeasured, as
are false-authorization and false-rejection rates on authorized faces.

## 2026-08-26 — Remove the virtual camera and its capture pipeline

### Objective

Remove the Windows virtual-camera feature and every module that existed only to
serve it, returning ProjectBlur to the browser detection-and-anonymization
prototype plus the standalone whitelist domain package.

### Work Completed

- Deleted the native Windows Media Foundation source (`native/virtual_camera/`).
- Deleted `src/projectblur/ingestion/` (camera and screen sources),
  `src/projectblur/pipeline/` (`virtual_camera.py`, `frame_bridge.py`, and the
  now-unused `high_resolution.py`), and `src/projectblur/virtual_camera_cli.py`.
- Deleted `scripts/{build,install,remove}_virtual_camera.ps1`,
  `benchmarks/virtual_camera_output_benchmark.py`, and the pipeline tests
  (`tests/pipeline/`).
- Dropped `mss` from `requirements.txt`; it was only used by the screen source.
- Updated current-state docs (`README.md`, `ARCHITECTURE.md`,
  `PROJECT_CONTEXT.md`, `.env.example`, `TASKS.md`) to remove the feature.

### Key Decisions

- `high_resolution.py` was removed as well: after the virtual camera, its only
  caller was the deleted publisher, and the browser path anonymizes in-canvas.
- Dated historical records (`docs/DECISIONS.md`, `docs/EXPERIMENTS.md`,
  `docs/METRICS.md`, `docs/MILESTONES.md`, earlier log entries) were preserved
  rather than rewritten. This entry supersedes `DEC-006` and `DEC-008`.

### Validation

- `python -m compileall src tests benchmarks examples`: passed.
- `python -m unittest discover -s tests -t . -p "test_*.py"`: 127 tests passed
  (149 before removal; the 22 removed were the virtual-camera pipeline tests).
- `from projectblur.web.app import app` and the anonymization, detection, and
  whitelist packages import cleanly with no dangling references.

### Remaining Limitations

Any future desktop or streamed output path must be rebuilt; only the browser
prototype produces anonymized output now.

## 2026-08-27 — Add MIT license and an open-source release plan

### Objective

Close the "no LICENSE file" gap before any public release, and record a
concrete plan for releasing ProjectBlur as open source to both contributing
developers and end users who only want to run the packaged app.

### Work Completed

- Added a top-level `LICENSE` (MIT), chosen directly by the user, covering
  ProjectBlur's own source. The file states explicitly that bundled or
  referenced third-party models and libraries carry separate licenses.
- Added `docs/RELEASE_PLAN.md`: license-closure checklist (flagging that the
  SFace model has no upstream license research doc yet, unlike YuNet's
  `yunet.md`, and that RetinaFace's upstream license check was never recorded
  as done despite being noted as required), repository-hygiene gaps
  (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.gitattributes`,
  issue/PR templates), the dual-audience distribution strategy building on the
  desktop launcher added in the previous session, a CI/CD plan for the current
  GitLab host and the possible future GitHub host, and a versioning/tagging
  plan addressing the earlier finding that `release/v0.1.0` and
  `release/v0.1.1` point at the same commit with no git tags.
- Linked the new plan from `README.md`'s documentation index.

### Key Decisions

- The GitHub migration itself was explicitly deferred by the user; this work
  only plans for it and does not touch git remotes, add GitHub-specific CI, or
  move any history.
- The plan does not treat "MIT license added" as closing every license
  question: model-specific verification remains open work, recorded as such
  rather than implied complete.

### Validation

- `python -m compileall src tests`: passed (no source files changed).

### Remaining Work

Everything in `docs/RELEASE_PLAN.md` sections 1 (remaining license checks), 2
(hygiene files), 3 (PyInstaller build and code signing), and 5 (real version
tag) is unstarted.

## 2026-08-30 — Publish anonymized capture to a virtual camera for OBS Studio

### Objective

Give ProjectBlur a live-stream output again after the 2026-08-26 removal, using
OBS Studio as the broadcaster rather than rebuilding a native camera driver.

### Work Completed

- Restored `src/projectblur/ingestion/` and `src/projectblur/pipeline/
  high_resolution.py` unchanged from before the removal.
- Added `pipeline/virtual_camera.py`: a `VirtualCameraSink` protocol, a
  `pyvirtualcam` adapter, latest-frame capture, output fitting, and the
  publishing loop. The deleted shared-memory transport, BGRA conversion, and
  native mapping attachment were not restored; `pyvirtualcam` accepts BGR
  directly.
- Added `pipeline/session.py` so the desktop interface can start and stop one
  run without a terminal, with device setup on the calling thread.
- Rewrote `virtual_camera_cli.py` against the new sink, adding `--whitelist`.
- Added `GET`/`POST`/`DELETE /api/stream` and a Stream tab to the browser page.
- Extended `anonymize_high_resolution_frame` with an optional whitelist and an
  `anonymized_detections` field distinguishing faces found from faces obscured.
- Moved `WhitelistPolicy` into `projectblur.whitelist`; `web.processing`
  re-exports it, so existing imports still work.
- Split `build_detector()` out of the web app's cached `get_detector()` so the
  publishing thread gets its own detector instance.
- Added `mss` and `pyvirtualcam` to `requirements.txt` and a `virtualcam` extra
  plus a `projectblur-virtual-camera` script to `pyproject.toml`.
- Updated `README.md`, `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `TASKS.md`, and
  added `DEC-009`.

### Key Decisions

- Depend on a virtual-camera driver another product installs rather than ship
  one. This reverses `DEC-006`'s "no OBS dependency" constraint, which the user
  changed deliberately when choosing OBS as the broadcaster.
- Keep the publisher fail-closed: a detection or anonymization failure sends a
  black frame and re-raises instead of publishing the source frame.
- Republish the last anonymized frame while a source stalls, so a consumer sees
  a steady frame rate rather than a dead camera.
- Window the per-frame timings to the most recent 3,000 samples so a long run
  does not grow without bound; the reported mean and P95 are therefore recent,
  while the counters stay cumulative.
- Keep `pyvirtualcam` out of the default install because it is GPL-2.0 and
  ProjectBlur is MIT.

### Validation

- `python -m unittest discover -s tests -t . -p "test_*.py"`: 157 tests passed,
  including 17 new pipeline tests.
- `python -m compileall src`: passed. Page JavaScript parsed with `node
  --check`.
- End-to-end on Windows 11 with OBS Studio's virtual camera installed: a solid
  red frame published through `PyVirtualCamSink` read back from the device as
  `B=0 G=0 R=253`, confirming a consumer application receives the published
  frames.
- `/api/stream` start, status, stop, duplicate-start rejection, and invalid
  input were exercised against a running server. A 1920x1080 screen source at
  1280x720 published 252 frames with 38.0 ms mean processing without the
  whitelist and 75.0 ms with it.

### Remaining Limitations

Throughput is below the 30 FPS target on the development machine and has not
been measured reproducibly or recorded as an experiment. Detector accuracy on
real faces is still unmeasured, so the published stream carries no validated
privacy guarantee. The virtual camera has not been exercised inside OBS Studio,
Zoom, Teams, or Meet by a person. Whether a distributed build may bundle
GPL-2.0 `pyvirtualcam` is unresolved. Running the browser preview and a
published stream at the same time contends for CPU and has not been measured.


## 2026-09-17 — Benchmark, select, and wire the production detector (SCRFD-2.5g)

### Objective

Run the Phase 2 benchmark harnesses, select a single production face detector on
evidence (recall-first, `EXP-006` / `DEC-011`), and wire it into the pipeline.

### Work Completed

- Added `benchmarks/onnx_inference_benchmark.py`: raw ONNX Runtime latency per
  execution provider (CPU / DirectML) with a locked thread count, saving
  immutable records with Git revision, weights SHA-256, and environment.
- Measured YuNet, SCRFD (500m/2.5g/10g), and RetinaFace (mv0.25/mv0.50/ResNet50)
  on CPU and DirectML at 640x640.
- Added `benchmarks/widerface_accuracy_benchmark.py`: WIDER FACE val recall and
  precision, size-stratified, at the pipeline detection resolution, IoU 0.5,
  aggregate-only output (no images/identities); dataset git-ignored under
  `datasets/` and `models/`.
- Added `SCRFDDetector` (`src/projectblur/detection/scrfd_detector.py`): standard
  InsightFace pre-process and 3-stride decode + NMS over ONNX Runtime with the
  project's EP selection; conforms to the `detect()` contract.
- Measured YuNet vs SCRFD on full WIDER val (3,226 images); ran a
  recall-vs-input-size sweep for SCRFD-2.5g (320/480/640).
- Wired SCRFD-2.5g as the production default in `web/app.py`, `virtual_camera_cli`,
  and `VirtualCameraSession`, with adaptive input size (CPU 480 / GPU 640) and
  `PROJECTBLUR_SCRFD_MODEL`/`_INPUT_SIZE`/`_CONFIDENCE` env vars.

### Key Decisions

- `DEC-011`: ship one validated detector, no user-facing model choice; define
  "lightweight" operationally (on-device, CPU baseline, scales via EP/resolution).
- `EXP-006`: selected SCRFD-2.5g — it beats YuNet on recall and precision at every
  operating point and is fastest on DirectML (12.4 ms); SCRFD-10g needs a GPU and
  SCRFD-500m has weaker small-face recall. RetinaFace was not adapted.
- Per-tier default input size from the recall-vs-resolution sweep: CPU 480
  (40 FPS), GPU 640 (99 FPS); 320 rejected (small-face recall collapses to 0.09).

### Validation

- `python -m unittest discover -s tests -t . -p "test_*.py"`: 190 tests passed
  (web default-detector tests updated to expect SCRFD).
- `python -m compileall src`: passed.
- Smoke test: `build_detector()` returns `SCRFDDetector`; `/health` reports
  `insightface-scrfd`.

### Result

SCRFD-2.5g is the wired production detector with size-stratified recall evidence
across YuNet and SCRFD. Accuracy is a ProjectBlur size-stratified recall, not the
official WIDER Easy/Medium/Hard AP.

### Remaining Limitations

- RELEASE BLOCKER: SCRFD/InsightFace weights are non-commercial research only and
  cannot be bundled in the MIT build as-is (see `DEC-011`, Phase 7).
- SFace recognition still runs on OpenCV, not ONNX Runtime.
- No Tier A/C hardware, no official WIDER AP, no recall-vs-resolution chart yet;
  numbers come from a shared dev machine with visible per-run variance.

## 2026-09-20 — Diagnose virtual-camera FPS and tune SCRFD detection

### Objective

Find why a screen share into OBS lags and reduce the per-frame detection cost.

### Work Completed

- Measured the screen pipeline per stage on the Tier B machine: grab (dxcam)
  ~0.1 ms, fit->720p ~4 ms, SCRFD detect ~34 ms CPU / ~21 ms DirectML, blur
  +4-6 ms. Detection is 80-85% of the frame; capture and blur are not the
  bottleneck.
- Optimised `SCRFDDetector._decode` to threshold scores before the per-anchor
  arithmetic, so a stride's ~12800 anchors are not multiplied/stacked when only a
  few (or none) pass — most streaming frames have few faces.
- Added an optional `intra_op_threads` cap to `execution_providers.create_session`
  and `SCRFDDetector` (env `PROJECTBLUR_SCRFD_INTRA_THREADS`), so detection can
  leave CPU cores for the capture/sender threads and reduce oversubscription.

### Key Decisions

- Kept ONNX Runtime defaults unchanged (thread cap is opt-in, `None` by default)
  to avoid regressing single-detector throughput without evidence.

### Validation

- `python -m unittest discover -s tests -t . -p "test_*.py"`: full suite passes,
  including two new `_decode` correctness tests and the GPU-fallback tests.
- `python -m compileall src`: passed.
- Standalone detect A/B on this idle machine is noisy (detect is dominated by the
  ~25 ms ORT forward pass): default threads ~39 ms, intra_op=6 ~33 ms, intra_op=4
  ~42 ms. The decode change is strictly less work on sparse-face frames.

### Result

The dominant FPS cost is SCRFD inference itself; capture (dxcam) and blur are
cheap. The decode and thread-cap changes are correct, low-risk polish; the large
levers remain detection interval, pixelate, a stable GPU, or a lighter model.

### Remaining Limitations

- The dev screen is static, so live-motion FPS cannot be measured here; per-stage
  numbers are the reliable evidence.
- DirectML on this machine can natively suspend/crash under load, causing stutter
  spikes; forcing CPU is stable but slower.

## 2026-09-28 — Add live-view mask stability, fail-safe, and confidence controls

### Objective

Stop live-view masks from dropping or jittering between detection rounds, fail
closed when detection is unavailable, and let the operator raise the detection
confidence threshold from the Main tab.

### Work Completed

- `LiveView.svelte`: IoU-matched client-side tracks with grow-fast/shrink-slow
  smoothing, linger after a missed detection, whole-frame fail-safe, and
  rectangle/rounded/ellipse mask shapes (`DEC-012`).
- New settings in `state.svelte.ts` (`maskShape`, `minConfidence`, `smoothing`,
  `lingerMs`, `failSafe`) and matching controls on the Main tab.
- `/api/detect` and `detect_image_bytes` accept `min_confidence`; weak
  detections are dropped before whitelist matching.

### Key Decisions

- Filter confidence on the server so the `DEC-007` response contract (no
  confidence scores) is unchanged.
- Fail-safe is on by default; mask shapes never uncover the padded box.

### Validation

- `PYTHONPATH=src python -m unittest discover -s tests/web -t . -p "test_*.py"`:
  33 tests passed, including two new `min_confidence` tests; full suite 196
  tests passed.
- `npm run check` (svelte-check): 0 errors, 0 warnings. `npm run build`: passed.
- Browser run with a synthetic canvas screen source (no faces): the frame was
  hidden before the first detection, visible during normal detection, visible
  1 s into a simulated `/api/detect` outage, hidden at 3 s, and visible again
  after recovery. `min_confidence` was sent with each request.

### Result

Implemented for the browser live view only. Tracking, linger, and mask shapes
were not exercised on real faces.

### Next Step

Run authorized camera trials to check mask alignment on moving faces and tune
the default smoothing and linger values.

## 2026-09-28 — Add emoji method, snapshots, presets, and remembered settings

### Objective

Give the Main tab a sticker-style anonymization method, a way to save an
anonymized still, one-click presets, and settings that persist across restarts.

### Work Completed

- `emoji` method in `LiveView.svelte`: strong pixelation under a selectable
  sticker; `api.ts` sends `pixelate` for it on the video and stream paths.
- Snapshot button saving the output canvas as a timestamped PNG.
- `presets.ts` with four presets and a Preset control that shows "Custom".
- `state.svelte.ts`: settings load from `localStorage` with per-key validation
  and save on every change; `resetSettings` plus a Settings-tab reset button.
- `desktop.py`: enable pywebview downloads.

### Key Decisions

- Recorded in `DEC-013`. The sticker is never the only anonymization: the face
  is pixelated underneath it.

### Validation

- `npm run check`: 0 errors, 0 warnings. `npm run build`: passed.
- `python -m compileall src examples tests`: passed. Full unit suite: 196
  tests passed.
- Browser checks (synthetic canvas source, faked `/api/detect` box, no real
  faces): preset apply/Custom state, persistence across reload, invalid stored
  values rejected, zero original pixels inside the emoji-masked box, and a
  640x360 PNG snapshot.

### Result

Implemented. Snapshot download inside the packaged desktop build was not run.

### Next Step

Build the desktop app and confirm the snapshot and video downloads save files.

## 2026-09-28 — Audit virtual-camera FPS and fix send pacing

### Objective

Measure how much frame rate reaches OBS through the virtual camera, find the
causes of the drop, and fix what can be fixed without changing privacy
behaviour.

### Work Completed

- Added `benchmarks/virtual_camera_fps_benchmark.py` (synthetic source, real
  SCRFD, synthetic face boxes, OBS or null sink, JSON records).
- `publish_anonymized_stream`: the sender now paces to absolute deadlines with
  `time.sleep` instead of `Event.wait`, and resynchronises after a stall.
- `LatestFrameCapture`: capture notifies a `Condition`; the processor waits with
  `wait_newer` instead of polling with a 2 ms `Event.wait` (really 15.4 ms). The
  empty-read retry uses `time.sleep`.
- `PyVirtualCamSink`: opens the device in NV12 when the size is even, converts
  each new frame once with `bgr_to_nv12`, and reuses it for repeats; it falls
  back to BGR for odd sizes or backends that reject NV12.
- Tests: pacing regression guard (fails on the previous code: 32 sends in
  1.5 s), `wait_newer`, NV12 layout (including height % 4 == 2), sink format
  selection and conversion reuse.

### Key Decisions

- Kept ONNX Runtime spinning and thread defaults: disabling spinning saved about
  one core in the pipeline but slowed standalone detection (`EXP-007`).
- Did not change anonymization output or the whitelist policy; those are
  proposals below.

### Validation

- Full unit suite: 203 tests passed. `python -m compileall src examples tests
  benchmarks`: passed.
- `EXP-007`: send FPS 21.5 -> 30.0 in every configuration; DirectML Gaussian
  unique FPS 21.0 -> 29.9; CPU Gaussian 18.1 -> 21.3; an ffmpeg consumer of the
  OBS Virtual Camera received 30.1 FPS.

### Remaining Limitations and Proposals

- CPU-only unique FPS stays near 21 (lower while OBS encodes). Proposal:
  run detection on its own thread and anonymize every frame with the newest
  boxes, as the browser live view does (`DEC-012`); needs a decision record.
- The Stream tab cannot enable the whitelist decision cache
  (`whitelist_reverify_interval`); with the whitelist on, each face costs about
  26 ms per detection frame.
- Server Gaussian blur uses a fixed kernel (45 px, sigma about 7 px) regardless
  of face size, and costs 4-5x pixelate. Proposal: scale blur to the face and
  blur a downscaled region.
- The removed native camera "ProjectBlur Camera (Windows Virtual Camera)" is
  still registered on the development machine and appears next to the OBS
  Virtual Camera in device lists.
- dxcam capture rate and real camera/screen sources were not measured.

## 2026-09-28 — Uninstall the retired native camera and verify consumers

### Objective

Remove the leftover "ProjectBlur Camera (Windows Virtual Camera)" from the
development machine and confirm which applications besides OBS can use the
virtual-camera output.

### Work Completed

- Ran the `remove --machine-com` command of the installed
  `ProjectBlurCameraControl.exe` elevated (as `scripts/remove_virtual_camera.ps1`
  did before its removal in `DEC-009`), stopped Frame Server around the delete,
  and removed `C:\Program Files\ProjectBlur`. Output: `removed=ProjectBlur
  Camera`, exit code 0.
- Verified afterwards: no "Windows Virtual Camera Device" in PnP, no ProjectBlur
  entry in DirectShow device lists or in HKLM/HKCU `CLSID` defaults.
- Ran `EXP-008` (DirectShow, two concurrent readers, Edge, Chrome, WinRT
  enumeration).
- README and the Stream tab now say which applications work and that the
  Windows Camera app and other Media Foundation-only apps do not see the device.

### Key Decisions

- The removal is a machine clean-up; the source had already been removed and
  superseded by `DEC-009`, so no new decision record.

### Validation

- `EXP-008` results: DirectShow 30.1 FPS, two readers 30.1 FPS each, Edge and
  Chrome received 1280x720 at 28.8-29.8 FPS, WinRT enumeration listed only the
  physical webcam.

### Remaining Limitations

- Zoom, Discord, Teams, Streamlabs, XSplit, and vMix were not run; support is
  inferred from their capture path.
- Media Foundation-only applications cannot use the output.
- Other machines that installed the native camera still need the same removal.

## 2026-10-01 — Report-ready benchmark figures from existing evidence

### Work completed and files

- Created `scripts/generate_report_benchmarks.py` and
  `tests/test_report_benchmarks.py`.
- Created ten files in `artifacts/report_figures/`: detector CPU and DirectML
  accuracy/latency PNGs, SCRFD resolution trade-off PNG, virtual-camera PNG,
  detector and virtual-camera summary CSV/PNG pairs, `BENCHMARK_SOURCES.md`,
  and `validation.json`. Six PNGs are white-background 300 DPI figures.
- Modified this log and added the completed task in `TASKS.md`. Application
  source, benchmark utilities, raw records, chart CSVs, and the old performance
  report were preserved.

### Implementation decisions

- Read 28 raw JSON records. Cross-model timing uses the documented September 16
  09:32 cohort; resolution uses the separate in320/in480/in640 cohort;
  virtual-camera uses all seven final fix2 OBS cases with exact stored labels.
- No benchmark value is hard-coded. CSVs retain stored precision; table PNGs
  round for display. Missing recall excludes latency-only RetinaFace candidates
  from scatter plots. SFace is not a face detector.
- SHA-256 joins validate detector model identity; unexpected providers,
  ambiguous cohorts, CSV disagreement and invalid numbers fail explicitly.
- Existing generated files are refused by default. `--replace-generated` replaces
  only the ten named report outputs. No benchmarks or application code changes.
- Installed matplotlib 3.11.2 with its dependencies into the existing local
  `.venv` for the requested rendering. Dependency manifests are unchanged;
  the script documents its optional matplotlib requirement.

### Commands and validation

Commands executed from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib
.\.venv\Scripts\python.exe scripts/generate_report_benchmarks.py
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m unittest tests.test_benchmarking tests.test_report_benchmarks -v
.\.venv\Scripts\python.exe -m compileall -q src examples tests scripts
.\.venv\Scripts\python.exe scripts/generate_report_benchmarks.py --replace-generated
```

- Seven unit tests passed (two existing preservation tests and five new
  integrity/rejection tests). Syntax validation passed. The full application
  suite was intentionally not run for this isolated visualization task.
- Compared exported CSV values with JSON-derived values; verified all six PNG
  dimensions and 300 DPI metadata; opened and visually checked every PNG for
  clipped labels, overlap and table legibility.
- Before/after hashes of all 67 JSON/chart/report source files matched.
- An additional subprocess check confirmed default overwrite refusal without
  file changes and explicit regeneration produced all ten byte-identical files.
- Live Git status is unavailable because this release folder has no `.git`.

### Limitations, discrepancies and manual checks

- ONNX speed is forward-pass speed, not adapter decode/NMS or integrated
  throughput. WIDER recall is size-stratified recall at confidence 0.5 and IoU
  0.5, not official AP. Virtual-camera inputs are synthetic; unique FPS is the
  publisher metric, not a consumer observation. No real-face privacy validation.
- Saved accuracy-provider metadata and virtual-camera active provider/model
  hash/resolved input size are missing. Recorded provider preferences remain
  literal; current harness context is clearly separated from run evidence.
- Existing detector CSV agrees with JSON; resolution FPS CSV contains display
  rounding. Legacy EXP-006 still has pending sweep text despite existing results.
  Post-fix performance-report section 8.5 values lack matching results.json
  entries and were excluded. These findings were reported before rendering and
  are recorded in `BENCHMARK_SOURCES.md`; historical reports were not rewritten.
- The raw processor identifier is retained without inferring a CPU SKU or GPU
  model from prose. Single-run results do not support statistical significance.
- Manual check remaining: insert PNGs at final A4 report width and inspect the
  exported Word/PDF page layout and captions. No model/runtime manual test needed.

### Documentation scope and proposed commits

- Updated `TASKS.md`, this development log, and new source/validation records.
  Architecture/context/decisions/research/experiments/milestones/presentation
  records remain unchanged: no architecture, model, experiment execution,
  milestone acceptance, or new research claim changed.
- No commits requested or created. Suggested grouping: (1) generator and
  integrity tests; (2) figures, tables, provenance and development/task records.
