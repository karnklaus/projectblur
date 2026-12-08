# ProjectBlur Decision Records

Create a new record when a decision changes. Mark the old record `Superseded`
and link the replacement; never delete historical rationale.

## DEC-001 — Isolate external detectors behind adapters

- Date: 2026-07-13
- Status: Accepted
- Related modules: `src/projectblur/detection`
- Related research: `research/external_repositories/retinaface.md`
- Related experiment: `EXP-001`

### Context

ProjectBlur needs to evaluate third-party face detectors without mixing their
source code or result formats into business logic.

### Options Considered

1. Copy detector repository source into ProjectBlur.
2. Call each detector directly throughout the application.
3. Use published packages through ProjectBlur-owned adapters.

### Decision

Use published external packages behind adapters in the detection module.

### Rationale

Adapters preserve attribution, limit coupling, normalize outputs, and allow a
detector to be replaced after evidence-based evaluation.

### Consequences

#### Positive

- External code remains separate and replaceable.
- Validation and error behavior can be tested without model inference.

#### Negative

- Each detector needs maintained mapping and compatibility tests.
- Package behavior and model assets still require integration validation.

### Validation Criteria

- Unit tests cover input and result normalization without network access.
- A real-model integration test confirms compatibility with a pinned version.
- A detector replacement does not require business-logic changes.

### Superseded By

None.

## DEC-002 — Use FastAPI for the browser-input blur prototype

- Date: 2026-07-13
- Status: Accepted for prototype scope
- Related modules: `src/projectblur/web`, `src/projectblur/anonymization`
- Related research: `research/external_repositories/retinaface.md`
- Related experiment: `EXP-001`

### Context

ProjectBlur needs a minimal interface that demonstrates the implemented
RetinaFace adapter and privacy-first blurring for images and browser-captured
frames without prematurely building the planned video architecture or React
application.

### Options Considered

1. Build FastAPI with a small server-rendered browser interface.
2. Add Flask as an alternative web framework.
3. Build the planned FastAPI and React stack immediately.

### Decision

Use FastAPI with a static HTML/JavaScript page for bounded image requests. The
page may capture a camera or shared screen through permission-gated browser APIs
and send frames sequentially through the same endpoint. Keep detection and
anonymization in reusable Python modules.

### Rationale

FastAPI was already the planned backend candidate, supports typed upload
validation, and allows a working web demonstration without adding a separate
frontend build system. The smaller scope limits architectural commitment.

### Consequences

#### Positive

- Demonstrates upload or browser capture, detection, blur, and response behavior
  end to end.
- Does not intentionally retain uploaded biometric media.
- Keeps UI, inference adapter, and anonymization responsibilities separate.

#### Negative

- TensorFlow/RetinaFace startup is heavy for a small prototype.
- Camera and screen preview uses repeated JPEG requests; inference concurrency,
  production streaming, authentication, and deployment hardening are not solved.
- Disabling upstream input upscaling improves latency but may reduce detection
  of small or distant faces; selectable live resolutions expose this prototype
  tradeoff for measurement.
- The static page is not evidence that React is the correct final frontend.

### Validation Criteria

- Offline tests mock RetinaFace inference and require no model download.
- The application and health endpoint start in the project virtual environment.
- Authorized manual testing confirms uploaded and browser-captured faces are
  detected and blurred, and media tracks stop when requested.

### Superseded By

None.

## DEC-003 — Use OpenVINO RetinaFace as the web prototype trial backend

- Date: 2026-07-14
- Status: Accepted for prototype latency evaluation; not a production detector
- Related modules: `src/projectblur/detection`, `src/projectblur/web`
- Related research: `research/experiments/openvino_retinaface_trial.md`
- Related experiment: `EXP-003`

### Context

The corrected TensorFlow RetinaFace path averaged 1.47 FPS at 640x360 in a
30-iteration synthetic sequential benchmark. ProjectBlur needs a more responsive
backend without discarding the RetinaFace evaluation path or coupling business
logic to one runtime.

### Options Considered

1. Keep TensorFlow RetinaFace as the web default.
2. Replace RetinaFace with an unrelated lightweight detector immediately.
3. Add the official Open Model Zoo RetinaFace model through a separate OpenVINO
   adapter and compare both under the same synthetic workload.

### Decision

Use OpenVINO RetinaFace with device `AUTO` as the default web prototype trial.
Keep TensorFlow available only through explicit configuration. Do not silently
fallback between runtimes, and do not claim production or accuracy selection.

### Rationale

OpenVINO AUTO averaged 6.09 FPS with P95 latency 0.1718 seconds, compared with
TensorFlow's 1.47 FPS and P95 0.7117 seconds at the same 640x360 synthetic input.
The adapters share a ProjectBlur-owned schema and can be compared or rolled
back independently.

### Consequences

#### Positive

- The synthetic adapter workload is approximately 4.13 times faster by mean
  throughput.
- TensorFlow is not imported when the OpenVINO backend is selected.
- OpenVINO can choose a suitable available device while explicit CPU/GPU
  configuration remains possible.

#### Negative

- The model requires a local download and conversion step.
- The legacy conversion toolchain is large and deprecated, so it is isolated
  from production dependencies.
- No authorized face dataset has validated detection agreement or small-face
  safety.
- The measured rate is still far below the unverified 30 FPS target.

### Validation Criteria

- Offline tests cover preprocessing, output schema, prior generation, decoding,
  non-maximum suppression, and missing-model errors.
- Local IR input/output names and shapes match the documented model.
- A reproducible benchmark records cold, mean, median, P95, minimum, maximum,
  and FPS for each backend/device.
- Authorized face tests must pass before any production detector decision.

### Rollback

Set `PROJECTBLUR_DETECTOR=tensorflow` to use the reference backend explicitly.
This is a diagnostic rollback, not an automatic failure fallback.

### Superseded By

None.

## DEC-004 â€” Add YuNet as an explicit experimental CPU detector

- Date: 2026-07-14
- Status: Accepted for experimental evaluation; not the default or production detector
- Related modules: `src/projectblur/detection`, `src/projectblur/web`
- Related research: `research/external_repositories/yunet.md`
- Related experiment: `EXP-004`

### Context

OpenVINO RetinaFace averaged about 164 ms per synthetic adapter call and the
manual browser preview reported about 5 FPS. ProjectBlur's unverified target is
30 end-to-end output FPS, while privacy-sensitive face misses remain a separate
selection constraint.

### Options Considered

1. Optimize JPEG transport while retaining a 164 ms every-frame detector.
2. Skip RetinaFace frames and add tracking before defining new-face fail-safe behavior.
3. Add a lightweight detector behind the existing adapter boundary, measure it,
   and retain RetinaFace as the default until accuracy evidence exists.

### Decision

Add OpenCV YuNet as an explicit `PROJECTBLUR_DETECTOR=yunet` experiment backend.
Keep OpenVINO RetinaFace as the default. Add server-stage timing and use the
existing JPEG path for the first controlled browser trial because synthetic
YuNet HTTP latency is already below the 30 FPS budget.

### Rationale

The dynamic-input OpenCV 5.x YuNet model produced 640x360 adapter P95 6.12 ms,
complete-function P95 6.92 ms, and local HTTP P95 9.20 ms on zero-face synthetic
input. These pass the provisional performance gates without introducing
detector skipping. They do not establish accuracy or privacy suitability.

### Consequences

#### Positive

- The experiment reuses the existing OpenCV dependency and detection schema.
- Model weights remain local, git-ignored, and hash-verified.
- RetinaFace, TensorFlow, and YuNet can be selected without business-logic changes.
- Per-stage headers make the next browser result easier to diagnose.

#### Negative

- A third adapter and model artifact require maintenance.
- YuNet thresholds and face misses are not calibrated for ProjectBlur.
- OpenCV emitted a new-graph-engine target warning during inference.
- Browser FPS, resource use, and real-face blur cost remain unmeasured.

### Validation Criteria

- Offline tests mock model inference and validate the documented 15-value schema.
- The downloaded model hash and OpenCV version are recorded.
- Synthetic adapter, server-function, and HTTP results are reproducible.
- A 300-frame authorized browser trial and face-size comparison must pass before
  any default-detector change.

### Rollback

At the time of this decision, unsetting `PROJECTBLUR_DETECTOR` or setting it to
`openvino` retained the RetinaFace path. After `DEC-005`, rollback requires the
explicit value `PROJECTBLUR_DETECTOR=openvino`.

### Superseded By

`DEC-005` supersedes only the web prototype default. YuNet remains under
evaluation for production use.

## DEC-005 — Make YuNet the performance-oriented web prototype default

- Date: 2026-07-15
- Status: Accepted for the web prototype; production detector selection remains pending
- Related modules: `src/projectblur/web`, `src/projectblur/detection`
- Related experiment: `EXP-004`
- Supersedes: `DEC-004` only for the prototype default

### Context

The OpenVINO RetinaFace browser path sustained roughly 4–6 FPS in local trials.
YuNet passed the provisional latency gates and two schema v2 sessions measured
46.986 FPS overall and 50.324 FPS for visible-tab samples. Authorized
face-detection accuracy, small-face misses, CPU, and RAM remain unmeasured.

### Decision

Use YuNet when `PROJECTBLUR_DETECTOR` is unset so the browser prototype is
responsive by default. Keep OpenVINO RetinaFace available explicitly through
`PROJECTBLUR_DETECTOR=openvino`. Treat this as a performance-oriented prototype
choice, not a production or privacy-safety selection.

### Consequences

- New clones prepare the smaller YuNet model for the default path.
- The default preview meets the provisional browser performance gate on the
  measured machine.
- Accuracy limitations must remain visible in user and presentation records.
- Existing deployments that require RetinaFace must set the backend explicitly.

### Validation Criteria

- Unit tests verify YuNet is the unset-environment default.
- Unit tests verify OpenVINO remains an explicit rollback with device metadata.
- The full offline suite and Python syntax validation pass.

### Migration and Rollback

Prepare YuNet with `scripts/prepare_yunet.ps1` before starting a new clone.
Set `PROJECTBLUR_DETECTOR=openvino` and prepare the OpenVINO model to roll back.
No detector failure triggers a silent fallback.

### Superseded By

`DEC-011` supersedes the default-detector choice: the production default is now
SCRFD-2.5g, selected by `EXP-006`. YuNet remains available as a fallback/legacy
backend, but is no longer the shipped detector.

## DEC-006 — Use a ProjectBlur-owned Windows 11 Media Foundation virtual camera

- Date: 2026-07-16
- Status: Accepted architecture; native prototype implemented
- Related modules: `src/projectblur/pipeline`, `native/virtual_camera`
- Related experiment: `EXP-005`
- Supersedes: the unevaluated `pyvirtualcam` direction for the Windows prototype

### Context

The browser prototype detects and blurs a reduced JPEG frame, then returns a
second JPEG as its output. Enlarging that frame reduces visible quality, and a
browser preview cannot be selected as a camera by conferencing applications.
The product requirement is to support both physical-camera and screen-capture
inputs without depending on OBS or another virtual-camera product.

Microsoft supports user-mode software virtual cameras through
`MFCreateVirtualCamera` on Windows build 22000 and newer. The reviewed official
Virtual Camera sample built successfully with Visual C++ 19.44 and Windows SDK
10.0.26100 on the development machine. This proves toolchain compatibility,
not ProjectBlur virtual-camera functionality.

### Decision

Target Windows 11 first. Capture a full-resolution physical-camera or screen
frame in a desktop ingestion process, create a reduced copy for detection,
scale detections back to source coordinates, blur the full-resolution frame,
and publish latest-only BGRA frames through a versioned shared-memory contract.
A ProjectBlur-owned Media Foundation custom media source will read that mapping
and expose one anonymized virtual camera through `MFCreateVirtualCamera`.

Keep virtual-camera access current-user scoped. `DEC-008` refines the COM
registration boundary after implementation showed that Windows Camera Frame
Server cannot activate an HKCU-only COM server. Do not implement a kernel-mode
camera driver, depend on OBS, or send full-resolution JPEG frames through the
browser round trip. Keep the existing FastAPI browser prototype available
until the native path passes its validation gates.

### Benefits and Trade-offs

- Full-resolution pixels outside blurred regions avoid browser JPEG
  downscaling and re-encoding.
- Webcam and screen capture share one detector/anonymizer/output boundary.
- The latest-only mapping prevents an output backlog.
- Windows 10 is not supported by the first implementation.
- A native COM media source, registration, installer, and release-signing
  process add substantial maintenance and security review.
- BGRA frame transport costs memory bandwidth and requires measurement before
  selecting 720p, 1080p, frame rate, or an NV12 conversion boundary.

### Migration

1. Introduce the high-resolution frame processor without changing the browser
   endpoint.
2. Validate the Python/native shared-memory header and latest-frame semantics.
3. Add the Media Foundation source and registrar behind explicit start/stop
   commands, following the elevation boundary in `DEC-008`.
4. Add desktop webcam and Windows Graphics Capture ingestion.
5. Make the web interface a control/preview surface only after native output
   passes compatibility, privacy, and performance tests.

### Rollback

Stop and remove the current-user-access virtual camera, unregister the
ProjectBlur machine COM CLSID, close its shared memory, and continue using the
existing FastAPI browser prototype. No existing endpoint or detector adapter
is removed by the migration.

### Validation Criteria

- Offline tests prove detection coordinates map back to the source frame while
  unaffected pixels retain their original resolution.
- Python and native code agree on header size, offsets, pixel format, sequence,
  dimensions, stride, timestamp, and payload size.
- The ProjectBlur camera registers and removes cleanly and streams in Windows
  Camera plus the named conferencing applications.
- Stale or invalid input produces a documented fail-closed frame rather than a
  raw or previously authorized image.
- Authorized 720p and 1080p trials record output FPS, P95 latency, CPU, memory,
  missed faces, blur flicker, and input type separately.

### Superseded By

`DEC-008` supersedes only the current-user COM registration detail; the chosen
Media Foundation architecture remains accepted.

## DEC-007 — Render live browser anonymization at source resolution

- Date: 2026-07-16
- Status: Accepted and implemented for the browser prototype
- Related modules: `src/projectblur/web`, `tests/web`
- Related experiments: `EXP-004`, `EXP-005`
- Complements: `DEC-006`

### Context

The original live browser path reduced the captured frame, encoded it as JPEG,
sent it through `/api/blur`, and displayed a second server-encoded JPEG. Even
when detection was fast, enlarging that returned frame reduced detail across
the entire preview. ProjectBlur already had evidence and offline primitives for
detecting on a reduced copy and mapping boxes to a source-resolution frame.

### Decision

Keep one source-resolution canvas for the exact captured frame and create a
separate reduced JPEG only for detector input. Add `/api/detect`, which returns
the detector-frame dimensions, face count, and bounding boxes without returning
an image, landmarks, or confidence scores. Scale the boxes in the browser and
apply the selected padding and blur to the matching source-resolution output
canvas. Process requests sequentially so a response cannot be applied to a
different frame.

Retain `/api/blur` for backward-compatible in-memory image/frame processing.
The browser remains a preview surface and does not become a virtual camera.

### Benefits and Trade-offs

- Pixels outside anonymized regions avoid the server output JPEG re-encode.
- The response payload is coordinates rather than a complete image.
- Freezing one source frame per request keeps detection coordinates aligned.
- Full-resolution browser canvases increase client memory and render work.
- Face regions are blurred on a hidden canvas and published to the visible
  canvas only after rendering succeeds; filtering is cropped to each padded
  region instead of re-filtering the complete frame.
- Canvas blur and OpenCV Gaussian blur are not pixel-identical and need visual
  privacy validation on authorized faces.
- Browser scheduling and background throttling limitations remain.

### Migration and Rollback

Metrics advance to schema v3 because returned-image decode becomes
source-resolution canvas render. Schema v2 measurements remain historical and
must not be combined with v3. Rollback changes the live client to `/api/blur`;
the legacy endpoint and tests remain available.

### Validation Criteria

- Offline tests prove `/api/detect` returns dimensions and boxes without image
  bytes or extra landmark/confidence data.
- Client JavaScript parses successfully and metrics expose `render_ms`.
- Authorized manual camera and screen trials verify box alignment, blur
  coverage, unchanged non-face detail, and sustained schema v3 performance.
- A detected face must never be rendered unblurred merely because local canvas
  rendering fails; fail-closed behavior remains required before production.

### Superseded By

None.

## DEC-008 — Use machine-visible COM with current-user camera access

- Date: 2026-07-16
- Status: Accepted and implemented for the Windows prototype
- Related modules: `native/virtual_camera`, `scripts`
- Related experiment: `EXP-005`
- Refines: `DEC-006`

### Context

The first registrar wrote the ProjectBlur media-source CLSID only under HKCU.
`MFCreateVirtualCamera` succeeded, but `IMFVirtualCamera::Start` rolled back with
`0x80070003`; Frame Server telemetry showed source initialization with zero
streams. A direct in-process COM probe activated the same DLL and returned one
stream, isolating the failure to the service boundary. Registering the CLSID
under HKLM made the camera enumerable. Leaving the DLL under the user's Desktop
then caused Frame Server activation to fail with `0x80070005`; installing it
under Program Files resolved the service-read boundary.

### Decision

Keep `MFVirtualCameraAccess_CurrentUser`, so only the installing account can
enumerate and activate its ProjectBlur camera. Register only ProjectBlur's
media-source CLSID machine-wide and install the DLL plus control executable
under `C:\Program Files\ProjectBlur\VirtualCamera`. Require explicit UAC for
installation and removal. Do not install a kernel driver or third-party virtual
camera.

The media source creates `Global\ProjectBlurFrame-<user SID>` with a protected
DACL limited to LocalSystem, LocalService, and that user. It accepts only the
versioned BGRA protocol, supports 720p/1080p NV12 or RGB32 at 30 FPS, and emits
black output when the frame is missing, stale beyond 500 ms, malformed, or the
wrong size. It never falls back to an unblurred physical source.

### Benefits and Trade-offs

- Camera enumeration stays per-user while the out-of-process Frame Server can
  resolve and load the COM media source.
- Program Files provides an appropriate service-readable deployment location.
- Installation and updates require administrator approval and briefly restart
  Windows Camera Frame Server when replacing an in-use DLL.
- The current development DLL is unsigned; release signing and installer
  hardening remain mandatory before distribution.
- Machine COM visibility increases review scope even though the camera device
  remains current-user scoped.

### Migration and Rollback

Build with `scripts/build_virtual_camera.ps1`, then run
`scripts/install_virtual_camera.ps1` elevated. The installer replaces the two
native binaries, removes any stale user-level CLSID override, registers the
machine CLSID, and starts the current-user camera. Roll back by running
`scripts/remove_virtual_camera.ps1` elevated; this removes the virtual device
and ProjectBlur COM registration without changing the FastAPI prototype.

### Validation Criteria

- Direct COM source probe returns one stream.
- The camera enumerates as `ProjectBlur Camera (Windows Virtual Camera)`.
- A no-publisher probe sustains black fallback output.
- Synthetic 720p and 1080p trials sustain 30 FPS with no duplicate, missing,
  stale, or fallback frames after warm-up.
- Removal leaves neither the camera device nor ProjectBlur CLSID registered.
- Target application compatibility and release-signature validation remain
  required before release.

### Superseded By

None.

## DEC-009 — Publish the virtual camera through pyvirtualcam and let OBS stream

- Date: 2026-08-30
- Status: Accepted and implemented
- Related modules: `src/projectblur/pipeline`, `src/projectblur/ingestion`,
  `src/projectblur/web`, `src/projectblur/virtual_camera_cli.py`
- Supersedes: the native Media Foundation output of `DEC-006` and `DEC-008`,
  which the 2026-08-26 removal entry in `docs/DEVELOPMENT_LOG.md` had already
  deleted

### Context

ProjectBlur had no live-stream output after the 2026-08-26 removal: only the
browser preview produced anonymized video, and it is visible solely inside the
ProjectBlur page. The product requirement is that a user can broadcast an
anonymized camera or screen.

Three routes were compared with the user. Pushing RTMP from ProjectBlur would
put the user's stream key inside this application and add continuous H.264
encoding on top of a CPU path that is already the bottleneck. Serving WebRTC or
HLS would require operating a media server. Rebuilding the native Windows Media
Foundation source of `DEC-006` would reintroduce a C++ COM component, an
elevated installer, and an unsigned DLL, for one operating system.

`DEC-006` had explicitly rejected depending on OBS. The user has since chosen
to depend on it: OBS Studio is the streaming application, so its virtual-camera
driver is already present on the target machine and its stream key handling is
already trusted by the user. That changes the constraint the earlier decision
was made under.

### Decision

Publish anonymized frames into a system virtual camera through `pyvirtualcam`,
and let a separate application do the broadcasting. ProjectBlur never holds a
stream URL, stream key, or platform credential.

Restore the removed `ingestion` and `high_resolution` modules unchanged, and
replace the deleted shared-memory publisher with a `VirtualCameraSink` protocol
plus a `pyvirtualcam` adapter. Do not ship a driver: `pyvirtualcam` writes into
one another product installed, OBS Studio's on Windows or `v4l2loopback` on
Linux. Expose the run through both a Stream tab backed by `/api/stream` and
`projectblur.virtual_camera_cli`, and allow one active run at a time.

Extend `anonymize_high_resolution_frame` with the whitelist, and move
`WhitelistPolicy` from `projectblur.web.processing` into
`projectblur.whitelist` so a non-web capture path can name it without depending
on the delivery layer. The opt-in default stays off, matching the browser view.

### Benefits and Trade-offs

- No native code, no installer, no elevation, no code-signing pipeline; the
  feature is pure Python and works on Windows, Linux, and macOS.
- The same output serves conferencing applications, not only OBS.
- Anonymization happens before the frame leaves the process, and a detection
  failure publishes black rather than the source frame.
- Verified on this machine: a solid-red test frame published through
  `PyVirtualCamSink` read back from the OBS Virtual Camera DirectShow device as
  `B=0 G=0 R=253`, proving the sink reaches a consumer application.
- ProjectBlur no longer owns its camera device: the driver, its name, and its
  availability belong to another product, and if the user has not installed one
  the feature cannot start.
- `pyvirtualcam` is GPL-2.0 while ProjectBlur is MIT. It is an optional
  `virtualcam` extra rather than a default dependency, and whether a
  distributed build may bundle it is an unresolved licence question.
- Capture and inference now run in the ProjectBlur process alongside the web
  server, so CPU contention between the browser preview and a published stream
  is possible and unmeasured.
- Throughput is below the 30 FPS target on the development machine and is not
  yet measured reproducibly.

### Migration and Rollback

`pip install -r requirements.txt` adds `mss` and `pyvirtualcam`. No existing
endpoint, detector adapter, or browser behaviour changes; the Stream tab is
additive and starts stopped. `WhitelistPolicy` moved but is still importable
from `projectblur.web.processing`.

Roll back by not starting a run: every other path is unaffected. Removing the
feature means deleting `pipeline/virtual_camera.py`, `pipeline/session.py`,
`virtual_camera_cli.py`, the `/api/stream` endpoints, and the Stream tab;
`ingestion` and `high_resolution` would then have no caller again.

### Validation Criteria

- Offline tests prove the publisher sends BGR frames, republishes the last
  frame while a source stalls, publishes black instead of an unprocessed frame
  when detection fails, and passes the whitelist through to anonymization.
- Offline tests prove an unmatched, unevaluated, or failing whitelist stage
  still anonymizes the face.
- A consumer application reads the published frames from the device.
- Reproducible throughput measurement with authorized inputs remains required
  before any performance claim, and detector accuracy on real faces remains
  unmeasured, so this path carries no validated privacy guarantee yet.

### Superseded By

None.

## DEC-010 — Standardize production inference on ONNX Runtime with selectable execution providers

- Date: 2026-09-15
- Status: Proposed; pending `EXP-006` evidence and a production-detector selection
- Related modules: `src/projectblur/detection`, `src/projectblur/pipeline`,
  `src/projectblur/desktop.py`
- Related decisions: refines `DEC-001` (the adapter boundary is preserved);
  relates to `DEC-003`, `DEC-004`, `DEC-005` (prototype detector/runtime trials)
- Related experiment: `EXP-006`

### Context

ProjectBlur is an open-source desktop application that end users run on their
own, highly varied hardware, from CPU-only laptops to desktops with a discrete
GPU. The product priorities for face detection are, in order, detection recall
(a missed face is an unblurred face and a PDPA leak), avoidance of dropped or
stale frames, and sustained live-stream FPS. The current code reaches detectors
through two different runtimes: OpenCV `dnn` for YuNet and OpenVINO for
RetinaFace. Neither exposes a portable, user-selectable CPU/GPU execution path
that works across consumer GPU vendors without a heavy, vendor-specific install.

### Options Considered

1. Keep per-detector runtimes (OpenCV `dnn`, OpenVINO) and add GPU support case
   by case.
2. Standardize on OpenVINO with `device="AUTO"` for CPU/GPU selection.
3. Standardize production inference on ONNX Runtime (ORT) with selectable
   execution providers: CPU, and DirectML for GPU on Windows; keep candidate
   models in ONNX behind the existing `DEC-001` adapter boundary.

### Decision

Adopt ONNX Runtime as the production inference runtime and keep every candidate
detector in ONNX format behind a ProjectBlur-owned adapter (`DEC-001`
preserved). Expose an execution-provider setting with three values: `Auto`
(default), `CPU`, and `GPU`. `Auto` selects the best provider ORT reports as
available on the machine; an explicit value overrides it. Provider selection is
fail-safe: if a GPU provider fails to initialize or fails at run time, the
detector falls back to CPU and the run continues, because stopping detection
would leave faces unblurred. Target DirectML as the primary GPU provider on
Windows so any vendor's GPU (NVIDIA, AMD, Intel) works without a CUDA/cuDNN
install; treat CUDA and TensorRT as out of scope for the default build. This is
a proposed direction, not an accepted production detector: the specific model is
selected only by `EXP-006`.

### Rationale

- One runtime removes duplicate code paths and makes the `EXP-006` model
  comparison fair, because every candidate runs through the same executor with
  the same thread controls.
- DirectML gives portable GPU acceleration across consumer GPU vendors on
  Windows with a far smaller and simpler install than CUDA, matching an
  open-source app that runs on machines ProjectBlur does not control.
- ONNX Runtime is MIT-licensed, consistent with ProjectBlur's MIT licence,
  unlike the GPL `pyvirtualcam` output path (`DEC-009`).
- Auto-detect with fail-safe fallback preserves the fail-closed behavior the
  project already requires.

### Consequences

#### Positive

- Portable CPU/GPU selection from one setting, across GPU vendors on Windows.
- Fair, single-runtime model benchmarking for `EXP-006`.
- An MIT-licensed inference dependency.

#### Negative

- Adds an `onnxruntime` / `onnxruntime-directml` dependency and a provider
  abstraction to maintain.
- Candidate models must be available or convertible to ONNX; YuNet currently
  runs through OpenCV `dnn` and would move to ORT for the production path.
- DirectML throughput and numerical parity across GPUs are unverified and must
  be measured, not assumed.
- CUDA and TensorRT users get no vendor-optimized path in the default build.

### Validation Criteria

- `EXP-006` reports recall (privacy-critical) and latency/FPS per candidate
  model, per hardware tier, and per execution provider under identical thread
  settings.
- Unit and functional tests prove `Auto` selects an available provider, an
  explicit provider is honored, and a failed GPU provider falls back to CPU
  without leaving a detected face unblurred.
- Detections are equivalent within a documented tolerance across CPU and GPU
  providers for the selected model.
- The added runtime's licence and install size are recorded before any
  distributed build bundles it.

### Superseded By

None.

## DEC-011 — Ship a single validated detection model with an operational "lightweight" definition

- Date: 2026-09-16
- Status: Accepted (positioning and scope); the specific model identity is chosen
  by `EXP-006` / Phase 3
- Related modules: `src/projectblur/detection`, `src/projectblur/inference`,
  `src/projectblur/web`, `MASTER_PLAN.md`, `PROJECT_CONTEXT.md`
- Related decision: relates to `DEC-010` (ONNX Runtime + EP); will supersede
  `DEC-005`'s prototype default when the production model is chosen
- Related experiment: `EXP-006`

### Context

ProjectBlur is an open-source, on-device, PDPA face-anonymization desktop app
that runs on users' own heterogeneous hardware. Two positioning questions arose:
(1) can the project still be called "lightweight" if the chosen detector is more
accurate and therefore heavier, and (2) should end users be able to choose the
detection model. "Lightweight" was being used loosely, and exposing a raw model
choice risks privacy — a user could pick a weak detector and silently leak faces
— alongside a larger install and a per-model validation and licence burden.

### Options Considered

1. Ship multiple detectors and let the user pick (a manual model dropdown).
2. Ship a small curated set exposed as presets (Fast / Balanced / Accurate).
3. Ship exactly one validated detection model, with no user-facing model choice;
   expose only privacy-safe quality knobs (execution provider, detection
   resolution, detection interval).

### Decision

Ship exactly one validated detection model (option 3). The model is selected by
evidence in `EXP-006` (recall-first). End users do not choose the detector.
User-facing tuning is limited to knobs that do not silently weaken privacy:
execution provider (Auto/CPU/GPU via `DEC-010`), detection input resolution, and
detection interval; each defaults to the safe setting and fails closed.

Define "lightweight" operationally as a system/deployment property, not "the
smallest possible model":

- runs fully on-device with no cloud or server;
- the base install (without the optional GPU and virtual-camera extras) stays
  small and dependency-light;
- meets a CPU-only baseline throughput target on a modest 4-core laptop
  (Tier A) at the default detection resolution — the exact FPS, RAM, and install
  size thresholds are fixed in Phase 3 once the model is chosen;
- scales up in accuracy and FPS on capable hardware through the execution
  provider and resolution knobs, never requiring a GPU for correct operation.

The reference class for "lightweight" is a local desktop tool versus a
cloud/GPU-server anonymization pipeline.

### Rationale

- A single validated model keeps the install small (honouring "lightweight" in
  the footprint sense), bounds the decode/adapter and licence surface, and gives
  one recall number to defend in the thesis.
- Removing user model choice removes a privacy foot-gun: no configuration can
  silently drop below the validated recall.
- Accuracy (recall) stays the primary objective; "lightweight" becomes a
  measurable constraint and the model choice becomes a documented Pareto decision
  rather than a contradiction.
- Resolution, interval, and execution provider remain as tuning that trades FPS
  for detail without changing the detector or its validated behaviour.

### Consequences

#### Positive

- Small, predictable install; one model to validate, licence-check, and document.
- Privacy-first by construction: the shipped operating point is the validated one.
- Clear, defensible thesis positioning: on-device, lightweight by baseline,
  accuracy tuned by hardware.

#### Negative

- Users with powerful GPUs cannot opt into a heavier, more accurate detector.
- The single choice must be re-evaluated if the use case or evidence changes;
  swapping it is a new decision, not a runtime toggle.
- "Lightweight" now requires stated thresholds and measurement, not a bare label.
- **Licence note (decision 2026-09-17: accepted/deferred):** the selected
  SCRFD-2.5g weights are InsightFace pretrained models, distributed for
  **non-commercial research use only**. This is within licence for the thesis
  (itself non-commercial research), so the project proceeds with SCRFD-2.5g and
  does not treat this as a current blocker. It becomes a blocker only for a
  **public or commercial redistribution** of a bundled build, which would then
  require one of: a redistributable/commercial licence, retraining or sourcing
  equivalent weights under a permissive licence, downloading the weights at first
  run with clear licence consent, or falling back to a permissively licensed
  detector (e.g. YuNet) for the distributed default. Tracked in `MASTER_PLAN.md`
  Phase 7.

### Validation Criteria

- `EXP-006` produces recall (by size/split) and speed per candidate; the selected
  model has the highest small-face recall within the CPU-baseline latency budget.
- Base install size, CPU-only baseline FPS, and RAM are measured and recorded
  against the operational definition before any "lightweight" claim ships.
- No user-facing setting can select a different detector; execution provider,
  resolution, and interval each default to the safe value and fail closed.

### Selected Model (2026-09-16)

`EXP-006` selected **SCRFD-2.5g** (`models/insightface/det_2.5g.onnx`, through
`src/projectblur/detection/scrfd_detector.py`) as the single production detector,
replacing the YuNet prototype default of `DEC-005`. On the WIDER FACE validation
set at 640 px it beats YuNet on recall and precision at every operating point
(small-face recall 0.242 vs 0.232 at confidence 0.50, and 0.395 vs 0.293 at
0.30) and is the fastest candidate on DirectML (12.4 ms, ~80 FPS).

Caveat recorded against the "lightweight" definition: SCRFD-2.5g is ~64 ms on the
Tier B CPU at 640 px (~15 FPS), so the CPU-only baseline does not reach 30 FPS at
that resolution. The CPU baseline must therefore ship with a reduced default
detection resolution and/or detection interval, and those defaults with their
measured recall/FPS must be fixed before any "lightweight" claim ships (a
recall-versus-resolution sweep is the immediate follow-up). SCRFD-10g had higher
recall but ~236 ms on CPU effectively requires a GPU, conflicting with the
CPU-only Tier A target; SCRFD-500m met the CPU budget but had weaker small-face
recall than YuNet at confidence 0.50.

CPU-baseline follow-up (resolved 2026-09-16): the recall-versus-resolution sweep
sets SCRFD-2.5g's default inference size to **480 px on the CPU-only baseline**
(40 FPS on Tier B, small-face recall 0.256 at confidence 0.30) and **640 px on
the DirectML/GPU path** (99 FPS, small-face recall 0.408). Input 320 was rejected
because small-face recall collapses (0.093). The model is unchanged; only its
input size scales with the execution provider, which satisfies the "lightweight"
CPU-baseline requirement while giving GPU users the higher recall. See `EXP-006`.

### Superseded By

None.

## DEC-012 — Stabilize live browser masks and fail closed when detection stops

- Date: 2026-09-28
- Status: Accepted and implemented for the browser live view (Main tab)
- Related modules: `frontend/src/lib/views/LiveView.svelte`,
  `frontend/src/lib/state.svelte.ts`, `src/projectblur/web`, `tests/web`
- Complements: `DEC-007` (response contract unchanged)

### Context

The live view drew the latest `/api/detect` boxes as-is. A missed detection
removed a face's mask for a whole detection round, box jitter was visible, and
before the first response or during a detector outage the raw frame was shown.
`DEC-007` lists fail-closed rendering as required before production. Operators
also had no way to trade false blurs against missed faces without restarting
the backend with a different detector threshold.

### Decision

- Keep faces as client-side tracks in normalized coordinates, matched to new
  boxes by IoU (>= 0.3). This is a lightweight matcher, not the planned
  ByteTrack/SORT integration.
- Smooth matched tracks asymmetrically: an edge moves outward to the new
  detection immediately and inward by an EMA (`smoothing`, capped at 0.8). A
  mask is therefore never smaller than the newest detection.
- Keep unmatched tracks for `lingerMs` (default 500 ms). Tracks expire only on a
  successful detection round, so an outage keeps the last masks as before.
- Fail-safe (default on): when no detection has succeeded yet, or none for
  2000 ms, render the whole frame reduced to a 32 px long edge with a notice.
- Mask shape (rectangle, rounded, ellipse) is visual only: the ellipse
  circumscribes the detected box and the rounded rectangle grows so its corner
  arcs pass through the padded box's corners.
- `/api/detect` accepts an optional `min_confidence` form field (default 0,
  meaning the detector's own threshold). Filtering happens on the server before
  whitelist matching; the response still carries no confidence scores.

### Benefits and Trade-offs

- A single missed detection no longer exposes a face; masks jitter less.
- Linger and outward snapping can briefly mask background where a face was.
- Smoothing makes a moving face's mask elongate in the direction of motion.
- Fail-safe hides the frame during model warm-up and whenever a detection
  round takes longer than 2000 ms, which can flicker on very slow hardware.
- `min_confidence` above the detector threshold reduces false blurs but can
  miss real faces; values below the detector threshold have no effect.
- These controls apply to the browser live view only; the video file and
  virtual-camera paths are unchanged.

### Migration and Rollback

Defaults keep behavior close to before except that fail-safe is on. Rollback:
set `smoothing` and `lingerMs` to 0 and disable fail-safe in the UI, or revert
`LiveView.svelte`. Omitting `min_confidence` keeps the previous endpoint
behavior, so older clients are unaffected.

### Validation Criteria

- Unit tests prove `min_confidence` drops weak detections before whitelist
  matching and that `/api/detect` still omits confidence data.
- `svelte-check` and the production build pass.
- A synthetic (no-face) screen source shows the fail-safe frame before the first
  detection and after 2000 ms of simulated detect failures, and the normal
  frame after recovery.
- Still required: authorized camera trials for mask alignment, linger, and
  smoothing on moving faces.

### Superseded By

None.

## DEC-013 — Live-view emoji method, snapshots, presets, and remembered settings

- Date: 2026-09-28
- Status: Accepted and implemented for the browser/desktop UI
- Related modules: `frontend/src/lib`, `src/projectblur/desktop.py`
- Complements: `DEC-012`

### Context

Operators asked for a friendlier anonymization style, a way to save an
anonymized still, one-click setting bundles, and settings that survive a
restart. A central configuration system is still planned (`TASKS.md`); the theme was
already stored in browser `localStorage`. pywebview blocks downloads by
default, so `<a download>` (already used by the Video tab) did nothing in the
packaged desktop app.

### Decision

- Add `emoji` as a fourth `Method`. The live view pixelates the face region to
  at most 6 blocks across first, then draws the sticker on top, so transparent
  glyph edges never reveal the face. Server paths (video file, virtual camera)
  have no sticker renderer and receive `pixelate` instead; the Video and Stream
  selects label this explicitly.
- Snapshot saves the current output canvas as PNG through a browser download.
  It is refused while "Hold to show original" is active, so it never saves the
  unmasked frame.
- Four built-in presets (Balanced = defaults, Maximum privacy, Fast, Friendly ·
  emoji) set anonymization, detection, and tracking values only. None disables
  the fail-safe. The Preset control shows "Custom" when no preset matches.
- Persist all UI settings in `localStorage` (`projectblur-settings`). On load,
  each saved value is accepted only if it has the default's type (and is in the
  allowed list for enum-like settings); anything else falls back to the
  default. Settings → "Reset all settings" restores defaults.
- Set `webview.settings["ALLOW_DOWNLOADS"] = True` in the desktop launcher.

### Benefits and Trade-offs

- A snapshot or a whitelisted face in it is a new file on disk that the user
  must handle under their own PDPA obligations; the app does not track it.
- Persisted settings include `whitelistEnabled` and `failSafe`, so a user who
  turns the whitelist on or the fail-safe off keeps that choice on next launch.
- `localStorage` is per WebView2/browser profile, not a project configuration
  file; it should migrate when the planned configuration system lands.
- Emoji appearance depends on the platform's emoji font.

### Migration and Rollback

A missing or corrupt saved entry loads defaults. Rollback: revert the frontend
changes (the saved key is then ignored) and remove the `ALLOW_DOWNLOADS` line.

### Validation Criteria

- `svelte-check` and the production build pass; full Python suite passes.
- Browser run: presets apply and show "Custom" after an edit; settings survive
  reload; invalid saved values fall back to defaults; with a synthetic source
  and a fake detection box, the emoji method left no original pixels inside the
  box and Snapshot produced a 640x360 PNG.
- Still required: snapshot download in the packaged desktop app, and real-face
  checks of the emoji method.

### Superseded By

None.

## Decisions Awaiting Evidence

Primary detector, tracker, embedding model, frame transport, detection interval,
anonymization technique, whitelist threshold, web stack, codec fallback, and
virtual-camera release packaging remain `Proposed` only when a complete
decision record is added with evidence. They are not accepted decisions today.
