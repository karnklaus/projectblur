# ProjectBlur Context

## Objective

ProjectBlur aims to provide privacy- and PDPA-conscious face anonymization for
images, video files, cameras, and live streams. The repository currently
contains independent OpenVINO and TensorFlow RetinaFace adapters, an experimental
OpenCV YuNet adapter, Gaussian face blurring, a whitelist domain package, and a
FastAPI prototype API plus a browser camera or screen preview. A desktop path
anonymizes a camera or the screen in Python and publishes it to a system
virtual camera, so a streaming application such as OBS Studio can broadcast it.
The browser does not expose image upload. YuNet is the current CPU
prototype default for responsiveness, while its accuracy remains under
evaluation; tracking and decision caching below are planned.

## Positioning (DEC-011)

ProjectBlur is positioned as an on-device, PDPA-conscious desktop tool, not the
smallest possible model. "Lightweight" is an operational, system-level claim:
it runs fully local with no cloud or server, keeps a small base install (GPU and
virtual-camera support are optional extras), and meets a CPU-only baseline
throughput target on a modest laptop at the default detection resolution, while
scaling up in accuracy and FPS on capable hardware through the execution-provider
and resolution knobs — never requiring a GPU for correct, fail-closed operation.

Accuracy (recall, especially on small faces) is the primary objective. The app
ships **exactly one validated detection model** and does not let end users choose
the detector, so no configuration can silently drop below the validated recall.
The specific model is selected by evidence in `EXP-006` (see `docs/DECISIONS.md`
DEC-010 for the runtime and DEC-011 for this positioning). User-facing tuning is
limited to execution provider (Auto/CPU/GPU), detection resolution, and detection
interval, each defaulting to the privacy-safe value.

## Architecture Evolution

The pipeline is a working direction, not a permanent constraint. Models,
libraries, component boundaries, and transport strategies may change when a
documented decision is supported by research, reproducible experiments, or
verified implementation constraints. Historical decisions and experiment
results must remain traceable in `docs/DECISIONS.md` and
`docs/EXPERIMENTS.md`.

## Core Pipeline

```text
Input Image / Video / Camera / Stream
        ↓
Frame Ingestion
        ↓
Face Detection
        ↓
Face Tracking
        ↓
Face Alignment
        ↓
Face Embedding
        ↓
Whitelist Matching
        ↓
Track Decision Cache
        ↓
Blur or Bypass
        ↓
Preview / Recording
```

Face detection through `src/projectblur/detection`, Gaussian anonymization, and
browser camera/screen preview are implemented as a prototype. The browser keeps
a source-resolution frame, sends a reduced still image sequentially for
detection, and renders returned face boxes locally. Continuous server-side
video transport, tracking, recognition, whitelist matching, and decision
caching remain planned.

## Core Behavior

The planned system will detect and track faces, reduce repeated inference using
track IDs, align faces before embedding, match embeddings against a whitelist,
keep authorized faces visible, and anonymize unauthorized faces. Face regions
should support configurable padding, pixelation, and Gaussian blur.

## Target Performance

These are unverified targets, not current performance claims:

- Approximately 30 FPS input
- CPU-first baseline with optional GPU acceleration
- Non-blocking web interface and real-time preview
- Reduced repeated recognition through tracking and decision caching

## Technology Status

| Area | Technology | Status |
| --- | --- | --- |
| Backend | FastAPI | Current in-memory image/frame prototype |
| Frontend | Server-rendered HTML/JavaScript | Current camera/screen preview with source-resolution local blur and privacy-safe metrics export; no image-upload control |
| CPU detection | OpenCV YuNet | Current web prototype default; repeated synthetic 640x360 adapter P95 5.01 ms and initial pipeline P95 6.92 ms, accuracy pending |
| Reference detection | OpenVINO RetinaFace ResNet50 | Current explicit reference; accuracy validation pending |
| Reference detection | TensorFlow RetinaFace | Current reference adapter; not preferred for live preview |
| GPU detection | YOLO nano with TensorRT | Under evaluation |
| Tracking | SORT or ByteTrack | Under evaluation |
| Face embedding | MobileFaceNet | Under evaluation |
| Whitelist search | FAISS HNSW | Under evaluation |
| CPU optimization | OpenVINO 2026.2.1 | Current prototype trial; 6.49 FPS in the 2026-07-17 repeated synthetic adapter benchmark |
| GPU optimization | TensorRT | Under evaluation |
| Anonymization | Gaussian blur | Current image/frame prototype |
| Screen ingestion | `mss` | Current virtual-camera input |
| Virtual-camera output | `pyvirtualcam` over an installed driver | Current desktop output; throughput unmeasured |

## Privacy Requirements

- Face images and embeddings are sensitive biometric data.
- Private datasets must not be committed.
- Logs must not expose identity or biometric information.
- Test assets must be synthetic, public-domain, or explicitly authorized.
- Outputs must not retain sensitive data longer than necessary.
