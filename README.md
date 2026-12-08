# ProjectBlur

ProjectBlur is an early-stage face-anonymization project for privacy- and
PDPA-conscious processing of images, recorded video, CCTV, and live streams.
The intended whitelist policy keeps authorized faces visible and anonymizes
unauthorized faces.

## Current status

The current prototype detects faces and applies blur through a small FastAPI
web interface. SCRFD-2.5g (InsightFace, via ONNX Runtime) is the selected default
detector (`DEC-011`), running on CPU or a DirectML GPU with its input size scaled
per hardware (480 on CPU, 640 on GPU); OpenCV YuNet remains a permissively
licensed fallback, and OpenVINO/TensorFlow RetinaFace remain explicit references.
Note: the SCRFD pretrained weights are non-commercial research only and are a
release-licensing item before any MIT distribution (`DEC-011`, Phase 7). The browser
captures a camera or shared screen at source resolution, sends a reduced JPEG
only for detection, and applies the returned face boxes to a source-resolution
canvas. The existing JPEG blur API remains reusable for in-memory images and
frames. A separate desktop path anonymizes a physical camera or the screen in
Python and publishes the result into a system virtual camera, so OBS Studio or
a conferencing application can consume it and do the actual broadcasting.
Tracking, recognition, and detection accuracy validation remain planned.


## Installation

Create a virtual environment and install the current dependencies:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

`requirements.txt` is the full development set. `pyproject.toml` keeps the
virtual camera behind a `virtualcam` extra (`pip install .[virtualcam]`)
because `pyvirtualcam` is GPL-2.0 while ProjectBlur is MIT; see
[`docs/DECISIONS.md`](docs/DECISIONS.md) `DEC-009`.

Prepare the default OpenCV 5.x-compatible YuNet model. The script downloads
about 230 KB into the git-ignored `models/` directory and verifies its pinned
SHA-256:

```powershell
.\scripts\prepare_yunet.ps1
```

Prepare the OpenCV SFace face-recognition model used by whitelist enrollment
and matching. The script downloads about 37 MB into the git-ignored `models/`
directory and verifies its pinned SHA-256:

```powershell
.\scripts\prepare_sface.ps1
```

Prepare the official Open Model Zoo RetinaFace reference model separately when
comparing or rolling back to OpenVINO. This creates an isolated conversion
environment and git-ignored model files:

```powershell
.\scripts\prepare_openvino_retinaface.ps1
```

The converter downloads a checkpoint of about 109 MB and produces an FP16 IR
with a weights file of about 55 MB. Model weights are not committed.

The TensorFlow RetinaFace reference is intentionally excluded from the default
runtime. Install it only for comparison or explicit rollback:

```powershell
python -m pip install -r requirements-tensorflow.txt
```

## Face detection

ProjectBlur has independent SCRFD (ONNX Runtime), OpenCV YuNet, OpenVINO
RetinaFace, and TensorFlow RetinaFace adapters in `src/projectblur/detection`.
The pipeline defaults to SCRFD-2.5g, selected on WIDER FACE recall evidence
(`EXP-006`) because it beats YuNet on recall and precision at every operating
point; YuNet remains a permissively licensed fallback and RetinaFace remains a
reference. Detection accuracy is measured as a size-stratified recall, not the
official WIDER Average Precision. Upstream source is not copied into the
production package.

See [`research/external_repositories/openvino_retinaface.md`](research/external_repositories/openvino_retinaface.md)
[`research/external_repositories/retinaface.md`](research/external_repositories/retinaface.md),
and [`research/external_repositories/yunet.md`](research/external_repositories/yunet.md)
for source, attribution, version, and local-model information.

## Running

The repository does not yet have packaging metadata, so add `src` to
`PYTHONPATH`. In PowerShell, run the example with an authorized image:

```powershell
$env:PYTHONPATH = "src"
python examples/retinaface_example.py path/to/image.jpg
```

Run the browser face-blurring prototype:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn projectblur.web.app:app --reload
```

On PowerShell, the repository shortcut sets the path and uses the project
virtual environment automatically:

```powershell
.\run.ps1
```

Build the Svelte interface once so the server can serve it (the backend serves
`frontend/dist` at `/`, and falls back to the legacy single-file page if no build
is present):

```powershell
npm --prefix frontend install
npm --prefix frontend run build
```

Everything then runs in one process — the FastAPI server serves both the UI and
the API, so there is no separate dev server and no proxy. For live UI
development you can instead run `npm --prefix frontend run dev` (which proxies
`/api` to the backend on port 8000).

Open `http://127.0.0.1:8000`. You can start a camera or share a screen. Camera
and screen access require explicit browser
permission; audio is not requested. Live sources offer 480, 640, and 960 pixel
detector-input modes and default to 640 pixels on their longest edge. The web
detector uses YuNet on CPU and processes one reduced frame at a time to avoid an
inference backlog. It returns face boxes rather than a re-encoded full frame;
the browser blurs those regions on the matching source-resolution frame.
The latest processed frame can be exported locally as matching original and
blurred PNG images.

The **Video file** tab uploads a recorded clip, blurs every detected face frame
by frame, and returns a re-encoded video to download. Inputs are read through
OpenCV's bundled FFmpeg (MP4, MOV, M4V, AVI, MKV, WEBM, MPEG, WMV, FLV); the
export container is selectable between MP4, MKV, MOV, and AVI. The chosen
anonymization method, strength, face coverage, and the whitelist opt-in all
apply. Processing runs synchronously in memory apart from two temporary files
the OpenCV reader and writer require, both removed before the response; audio is
never decoded, so the exported clip is silent. The upload ceiling defaults to
200 MB; set `PROJECTBLUR_MAX_VIDEO_BYTES` to a whole number of megabytes to
change it.

### Streaming to OBS Studio

The **Stream** tab publishes an anonymized camera or screen into a system
virtual camera. Choose the source, output size, anonymization method, and
whether enrolled faces stay visible, then select **Start virtual camera**. In
OBS Studio add **Sources > Video Capture Device**, pick the virtual camera the
tab reports, and start the stream from OBS as usual. ProjectBlur never handles
a stream URL or stream key: those stay in OBS.

The same run is available without the interface:

```powershell
$env:PYTHONPATH = "src"
python -m projectblur.virtual_camera_cli --source screen --monitor 1
python -m projectblur.virtual_camera_cli --source camera --device 0 --whitelist
```

A virtual-camera driver must already be installed. On Windows that is the
driver the OBS Studio 26-or-newer installer registers; on Linux it is
`v4l2loopback`. ProjectBlur installs no driver of its own. Only one run may be
active at a time, because a virtual-camera device accepts one producer.

On Windows the OBS virtual camera is a DirectShow device, so it works in
applications that read cameras through DirectShow or through Chromium, not only
in OBS (`EXP-008`). Verified on the development machine: a DirectShow reader
(`ffmpeg -f dshow`) received 30 FPS, two readers at once each received 30 FPS,
and headless Microsoft Edge and Google Chrome listed "OBS Virtual Camera" and
received 1280x720 at 30 FPS. By the same mechanisms, Streamlabs, XSplit, vMix,
Zoom, Discord, Teams, and Google Meet in Chrome or Edge are expected to work;
they were not tested. The device does **not** appear to Windows Runtime /
Media Foundation-only applications such as the Windows Camera app.

Screen capture uses the fast DXGI backend (`dxcam`, MIT) when it is installed
and falls back to `mss` otherwise; force one with `--screen-backend`. Capture a
smaller area with `--region left,top,width,height`. For higher throughput,
`--detection-interval N` runs the detector on one of every `N` frames and reuses
the previous frame's faces in between; it defaults to `1` (detect every frame)
because a larger interval can briefly leave a fast-moving face uncovered, so
raise it only with a small `N` and a generous `--padding-ratio`.

Frames are anonymized inside ProjectBlur before they reach the virtual camera.
If detection or anonymization fails, the publisher sends a black frame and
stops instead of publishing an unprocessed one. Detection accuracy on real
faces is still unmeasured, so this is not a validated privacy guarantee.

Run the OpenVINO RetinaFace reference backend explicitly:

```powershell
$env:PROJECTBLUR_DETECTOR = "openvino"
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn projectblur.web.app:app --reload
```

The status line reports detector and total server milliseconds. YuNet's faster
preview is performance evidence only; do not interpret it as proof of
face-detection safety or production readiness.

Live camera and screen sessions now collect bounded performance metrics in
browser memory. The panel shows rolling throughput, P95 latency, and iterations
below 30 FPS. Stop the source and choose **Export metrics** to download a JSON
record containing timing, dimensions, settings, and face counts only. See
[`docs/METRICS.md`](docs/METRICS.md) for schema and privacy details.
Presentation callbacks are measured separately and never block the processing
loop; visibility, warm-up, capture/JPEG stalls, and full-resolution canvas
render time are included in schema v3. Schema v2 exports describe the older
returned-JPEG preview and are not directly comparable.
Keep the ProjectBlur page visible for real-time preview: measured background-tab
capture was throttled to roughly one iteration per second during long hidden
periods.

Inputs are processed in memory without intentional persistence. The browser
live preview is not itself a virtual camera; use the **Stream** tab above to
publish an anonymized source to other applications. Set `PROJECTBLUR_DETECTOR=openvino` to use the OpenVINO reference
and `PROJECTBLUR_OPENVINO_DEVICE=CPU` to force its CPU device. The legacy
reference is `PROJECTBLUR_DETECTOR=tensorflow` after installing
`requirements-tensorflow.txt`; detector failures never trigger a silent
fallback.

## Testing

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -t . -p "test_*.py" -v
python -m compileall src examples benchmarks tests
```

Run the reproducible synthetic backend benchmark:

```powershell
$env:PYTHONPATH = "src"
python benchmarks/retinaface_backend_benchmark.py --backend openvino --device AUTO
python benchmarks/retinaface_backend_benchmark.py --backend yunet --mode pipeline
```

Every successful detector benchmark automatically writes a
unique, timestamped JSON record under `artifacts/benchmarks/`. The record
includes runtime/package versions, Git revision and dirty state, configuration,
raw timing statistics, limitations, and local model hashes when available.
Use `--output` only when an exact new path is required; benchmark evidence is
never overwritten. See `docs/TESTING.md` and `docs/METRICS.md` before using the
results in a paper.

See `docs/TESTING.md` for POSIX commands and model-test rules.

## Project structure

- `src/projectblur/detection/`: external face-detector adapters
- `src/projectblur/anonymization/`: reusable face-blurring operations
- `src/projectblur/whitelist/`: enrollment, embedding, and fail-closed matching
- `src/projectblur/ingestion/`: physical-camera and screen frame sources
- `src/projectblur/pipeline/`: full-resolution anonymization and virtual-camera
  publishing
- `src/projectblur/web/`: FastAPI prototype and browser interface
- `tests/`: mocked detector, anonymization, whitelist, pipeline, and
  image-processing unit tests
- `examples/`: runnable integration examples
- `benchmarks/`: reproducible non-biometric performance scripts
- `scripts/`: local model preparation utilities
- `research/`: local research material and external dependency summaries
- `docs/`: research and testing indexes
- `artifacts/`: commit-safe benchmark, chart, diagram, screenshot, and demo
  evidence; sensitive or large artifacts are prohibited

## Third-party dependencies

RetinaFace is used through OpenVINO/Open Model Zoo and the published
`retina-face` reference package. Upstream sources and model artifacts remain
external; see the records under `research/external_repositories/`.

Virtual-camera output uses `pyvirtualcam` (GPL-2.0) and screen ingestion uses
`mss` (MIT). `pyvirtualcam` writes into a virtual-camera driver installed by
another product, such as OBS Studio on Windows or `v4l2loopback` on Linux.
Because its licence differs from ProjectBlur's MIT licence, it is an optional
extra rather than a default dependency, and whether a distributed build may
bundle it is an open licence question recorded in `docs/RELEASE_PLAN.md`.

## Privacy warning

Do not commit personal face images, biometric embeddings, whitelist data, raw
CCTV footage, secrets, or private model files. Use only synthetic,
public-domain, or explicitly authorized test assets.

## Agent documentation

- `AGENTS.md`: repository instructions for AI agents
- `PROJECT_CONTEXT.md`: goals, scope, and technology status
- `ARCHITECTURE.md`: implemented and planned component boundaries
- `CODING_RULES.md`: code, dependency, privacy, and test rules
- `TASKS.md`: verified completed work and pending decisions
- `docs/RESEARCH.md`: research and external technology index
- `docs/TESTING.md`: commands and test constraints
- `docs/DEVELOPMENT_LOG.md`: chronological significant development work
- `docs/DECISIONS.md`: architecture and technology decision history
- `docs/EXPERIMENTS.md`: reproducible experiment plans and measured results
- `docs/MILESTONES.md`: evidence-linked project progress
- `docs/PRESENTATION_NOTES.md`: presentation material traceable to evidence
- `docs/RELEASE_PLAN.md`: open-source release plan (license, packaging, hosting)

Architecture and technology choices may change when credible research,
reproducible measurements, or verified implementation constraints justify the
change. Planned and evaluated approaches are not current capabilities.
