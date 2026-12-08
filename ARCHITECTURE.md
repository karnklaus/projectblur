# ProjectBlur Architecture

## Architecture Status and Evolution

This document distinguishes `Current`, `Planned`, `Under evaluation`,
`Deprecated`, and `Rejected` designs. Current code is not an immutable target.
Significant changes require evidence, impact analysis, migration and rollback
plans, tests, and a new entry in `docs/DECISIONS.md`. Superseded designs remain
in the decision history rather than being erased.

## System Overview

**Current:** The implemented surface is deliberately small: the detection
package adapts OpenVINO RetinaFace, TensorFlow RetinaFace, and experimental
OpenCV YuNet backends into a shared ProjectBlur-owned result shape, the
anonymization package applies Gaussian blur to detections, and a FastAPI
prototype API handles bounded in-memory images and reduced detector frames
captured by the browser from a camera or shared screen. The browser renders
returned face boxes on a matching source-resolution canvas. The web page has a
separate Whitelist tab that enrols people from reference photos and lists,
suspends, or removes them, and its live view has an opt-in toggle that keeps
enrolled faces visible. A second output path anonymizes a desktop camera or
screen entirely in Python and publishes it to a system virtual camera; it
consults the same whitelist behind the same opt-in. Tracking, decision caching,
and centralized configuration are planned. Whitelist accuracy and its similarity threshold remain unmeasured.
Library modules use Python's standard `logging` API. Unit tests mock external
model inference.

## Browser Input Prototype

**Current:** `src/projectblur/web/app.py` retains `/api/blur` for bounded
in-memory decode, detection, Gaussian blur, and JPEG responses. The live browser
path instead copies each source frame at its original dimensions, creates a
reduced detector JPEG, and sends it to `/api/detect`. That endpoint returns only
the reduced-frame dimensions and face bounding boxes. The browser scales those
boxes and blurs the matching source-resolution canvas, so pixels outside face
regions do not pass through a server JPEG re-encode. The browser can explicitly
download the latest matching original and blurred canvases as PNG files;
downloads are user-initiated and are not persisted by the server. Detector
inputs offer 480, 640, and 960 pixel maximum-edge modes and default to 640
pixels. Frames remain sequential to prevent client request backlog; this is not
a production video protocol. A lock serializes prototype inference calls
because backend concurrency has not been validated. The default web detector
is OpenCV YuNet on CPU; OpenVINO RetinaFace ResNet50 and TensorFlow remain
explicit references.

**Current / Under evaluation:** YuNet is the web prototype default after passing
the synthetic adapter and in-process server
latency gates in `EXP-004`. Two schema v2 screen-share sessions achieved 46.986
FPS overall across 7,425 samples; the visible subset achieved 50.324 FPS with
23.9 ms P95 processing latency. This default is a performance-oriented
prototype choice, not a production-detector selection. Authorized face misses remain unmeasured. The
schema v2 measurements used the former returned-JPEG path. The source-resolution
canvas path starts metrics schema v3, so its performance must be measured again
and must not be combined with schema v2 results.

**Current:** Live sessions automatically collect bounded, privacy-safe metrics
in browser memory. Schema v3 processing measurements include source-resolution
capture, reduced detector JPEG, coordinate request/response, server stages, and
source-resolution canvas render. Presentation callbacks are observed separately
without blocking the sequential processing loop. Samples include document
visibility, warm-up, and capture-stall markers.
The UI shows a rolling 300-sample summary and can export retained per-frame
values as JSON. Exports contain dimensions, settings, timing, and face counts
but no image, identity, URL, or title data. Metrics are not persisted by the
server.

Browser background execution is not a reliable 30 FPS path. Intentional hidden
periods caused capture/JPEG to fall to approximately one iteration per second,
even though non-blocking presentation timing allowed the processing loop to
continue. A worker/media pipeline or non-browser runtime must be evaluated
separately if background operation is a hard requirement.

Lower capture resolution reduces latency but can reduce detection of small or
distant faces. This tradeoff must be measured with authorized face inputs before
selecting a production setting.

Browser capture requests video only and requires user permission. Stopping the
source stops all acquired media tracks; ending browser screen sharing also
stops the preview loop. The result is visible only in the ProjectBlur page. It
is not a virtual camera or replacement stream for other applications.

The live preview blurs every detection unless the operator turns on **Keep
enrolled faces visible**. With it on, `/api/detect` embeds and matches each
face and returns an `authorized` flag per box; the browser leaves authorized
boxes unblurred and still anonymizes every other box, including any the
whitelist stage could not evaluate. The toggle is off by default, so the
prototype pays no recognition cost and anonymizes everyone unless an operator
opts in. No capture path beyond the browser prototype consults the whitelist.

## Virtual-Camera Output

**Current:** `src/projectblur/pipeline` publishes anonymized live frames into a
system virtual camera so a streaming or conferencing application can select
them as an ordinary webcam. `src/projectblur/ingestion` adapts a physical
camera (OpenCV, Media Foundation on Windows) and the screen (`mss`) into one
frame contract. A capture thread keeps only the newest frame, so a slow
detector drops frames rather than building a backlog of stale video. Each frame
is fitted to the device's exact size with aspect ratio preserved and black
padding, detected on a reduced copy, anonymized at full resolution through
`anonymize_high_resolution_frame`, and sent in BGR.

The device itself is provided by `pyvirtualcam`, which writes into a
virtual-camera driver another product already installed: OBS Studio's on
Windows, `v4l2loopback` on Linux. ProjectBlur installs no driver. `DEC-009`
records this choice and supersedes the removed native Media Foundation source
of `DEC-006` and `DEC-008`.

Two entry points drive the same publisher: the **Stream** tab
(`GET`/`POST`/`DELETE /api/stream`), and `projectblur.virtual_camera_cli`.
`VirtualCameraSession` owns the publishing thread and permits one active run,
because a virtual-camera device accepts one producer and a second capture of
the same device would compete with the first. Device setup happens on the
calling thread so a missing driver or busy camera is reported to the caller
rather than lost in a background thread. The session builds its own detector
instance: the request path shares one cached detector behind an inference lock,
and sharing a single detector across threads has not been validated.

**Current:** The published path is fail-closed. If detection or anonymization
raises, the publisher sends a black frame and re-raises rather than publishing
the source frame, so a failure cannot leak an unprocessed face into a live
stream. When the source stalls, the most recent anonymized frame is republished
so the consumer sees a steady frame rate instead of a dead camera. Status
returned to a client carries device names, settings, and counters only, never a
frame, face, or enrolled identity.

**Under evaluation:** throughput. A 1920x1080 screen source published at
1280x720 with YuNet on this development machine measured roughly 38 ms mean
per-frame processing without the whitelist and roughly 75 ms with it, which is
below the 30 FPS target. This is a single unrecorded observation on one
machine, not a benchmark; a reproducible measurement with authorized inputs is
still required.

## Process Architecture

**Planned:** A three-stage process architecture is planned:

1. An ingestion process reads images, files, cameras, or streams.
2. An inference process performs detection, tracking, and recognition.
3. A rendering/output process applies anonymization and publishes previews or
   recordings.

Two output paths exist today, both inside one process: the FastAPI server
detects on a reduced frame and returns coordinates for the browser to render,
and the virtual-camera publisher runs capture, detection, and anonymization on
its own threads. Separate ingestion, inference, and output processes are not
implemented.

## Whitelist Enrollment and Matching

**Current:** `src/projectblur/whitelist` implements enrollment, embedding,
local storage, and fail-closed matching. `WhitelistPolicy` bundles the
embedder, store, and threshold in the domain package so every capture path
names the same thing without depending on the web layer. The web layer exposes
enrollment as a separate Whitelist tab (`GET`/`POST`/`PATCH`/`DELETE
/api/whitelist`) and an opt-in live toggle that passes `whitelist_enabled` to
`/api/detect`; the virtual-camera publisher takes the same opt-in through
`/api/stream` or the CLI's `--whitelist` flag. Both default to off, so an
operator must deliberately ask for enrolled faces to stay visible. OpenCV SFace is the implemented embedder because it
reuses the OpenCV dependency the project already installs and consumes the same
five landmarks (`right_eye`, `left_eye`, `nose`, `mouth_right`, `mouth_left`)
that every detector adapter already returns.

**Under evaluation:** the similarity threshold and the choice of embedding
model. `DEFAULT_SIMILARITY_THRESHOLD` (0.363) is the value published upstream
for SFace, not a ProjectBlur measurement, and no accuracy has been measured on
authorized faces. A future experiment must report false-authorization and
false-rejection rates before any privacy claim rests on this stage, and the
calibration must favour false rejection over false authorization.

### Enrollment and Matching Flow

Enrollment decodes a reference photo, requires exactly one detected face
(rejecting zero or several so an ambiguous photo is never silently guessed),
aligns the crop with the detector landmarks, extracts an L2-normalized SFace
embedding, and stores `{label, embedding, model_version, enrolled_at}` plus an
optional operator note and consent date. The decoded image and the aligned
crop are held only for the request; no reference image, crop, or raw pixel is
persisted, logged, or returned. Matching aligns and embeds a live detection
with the same model, then takes the nearest stored embedding above the
threshold by a brute-force cosine scan. Any failure or uncertainty —
unusable landmarks, a missing or broken model, an unreadable store, or a
`model_version` mismatch — resolves to `authorized = False`, so the detection
stays anonymized. Leaving an unauthorized face visible is the privacy-critical
failure; mistakenly blurring an authorized one is not.

### Storage and Module Boundary

`JsonWhitelistStore` persists one local JSON file holding embeddings, labels,
and operator notes only — never image data — and writes atomically through a
temporary file. It depends on neither OpenCV nor an embedding framework, so it
can be tested with synthetic vectors and cannot acquire a path that writes
pixels. The store file is biometric data: it lives under the git-ignored
`data/whitelists/` and must stay out of version control. The package mirrors
the `detection`/`anonymization` adapter pattern: business logic depends on the
`FaceEmbedder` and `WhitelistStore` protocols, not on a concrete model or file
format, and the anonymization package still performs no recognition.

## Detection-by-Tracking

**Planned:** The pipeline runs detection periodically, tracks faces between
detection frames, and caches recognition/anonymization decisions by track ID.
Recognition should run again when tracking quality drops or cached identity
confidence expires. The cadence and expiry policy are to be confirmed.

## Standard Detection Schema

Both detector adapters return `list[Detection]`, where `Detection` is a
ProjectBlur-owned `TypedDict` defined in
`src/projectblur/detection/schema.py`:

```python
{
    "confidence": 0.98,
    "bbox": {"x1": 100, "y1": 80, "x2": 220, "y2": 240},
    "landmarks": {"nose": [160.0, 150.0]},
}
```

The end-to-end schema is not finalized. A proposed future domain result adds
`track_id`, `identity`, `authorized`, and `anonymize`. These fields must not be
added to detector adapters until the domain boundary and compatibility policy
are decided.

## Module Boundaries

- External detector adapters belong in `src/projectblur/detection`.
- Business logic must not depend directly on a detector library.
- Tracking must remain independent of UI code.
- Anonymization must not perform recognition.
- Frame ingestion adapters must not detect or anonymize.
- A virtual-camera sink must receive only already-anonymized frames.
- API endpoints must not contain the complete inference pipeline.
- Configuration must be separated from implementation when introduced.
- The web layer may orchestrate adapters and domain operations but must not
  implement detection or anonymization algorithms itself.

## Failure Handling

- Missing models or dependencies: fail with an actionable configuration error.
- Invalid images: reject before inference.
- No face detected: return an empty detection list.
- Camera unavailable or stream disconnected: report degraded input state and
  allow controlled retry or shutdown.
  physical or screen source.
- Missing video codec: report the unavailable output and preserve other safe
  outputs where possible.
- GPU unavailable: use a configured CPU fallback only when equivalent safe
  behavior is available; never silently change model semantics.
