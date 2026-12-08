# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The primary user is a person broadcasting or hosting an online meeting who
needs faces other than their own kept private on camera. They operate the
interface while they are themselves on camera, so they interact with it in
glances between other tasks rather than with sustained attention.

This is a real working tool, not a demo: the user keeps it open and running
continuously for long sessions.

## Product Purpose

ProjectBlur anonymizes faces for privacy- and PDPA-conscious processing of
images, recorded video, CCTV, and live streams. The browser surface is the live
prototype: it captures a camera or shared screen, detects faces, and renders
anonymized output locally so the operator can see what is being protected while
it happens.

Success is that the operator can tell, at a glance and without interrupting
their broadcast, whether anonymization is currently working.

## Positioning

The intended policy is whitelist-based: registered or authorized faces stay
visible while unregistered faces are anonymized. That policy is planned, not
implemented — the current prototype anonymizes every detected face.

## Operating Context

The operator runs the app locally in a browser alongside a broadcast or meeting.
The browser captures at source resolution, sends a reduced JPEG to the local
FastAPI server for detection only, and applies the returned face boxes to a
source-resolution canvas locally. Audio is never captured. Camera and screen
permissions are granted through the browser.

Sessions are long and continuous. The interface competes for attention with the
broadcast itself.

## Capabilities and Constraints

Implemented in this surface:

- Camera or screen capture as the live source, started and stopped by the operator
- Detection detail selection (480 / 640 / 960 px) affecting only the AI input;
  output stays at source resolution
- Blur strength (3–99, odd) and face coverage padding (0–0.5)
- Original vs anonymized view switching
- Single-frame export of the original or the blurred result
- An in-browser performance log (throughput, P95 pipeline, P95 detect/server,
  P95 capture/render, frames below 30 FPS, hidden samples) exportable as JSON

Backend routes: `GET /`, `GET /health`, `POST /api/blur` (JPEG/PNG/WebP upload),
`POST /api/detect` (reduced browser frame, returns boxes).

Technical constraints:

- Single self-contained `src/projectblur/web/static/index.html`; no build step
  and no external dependencies, per `AGENTS.md`
- The browser exposes no image-upload control, even though `/api/blur` exists
- OpenCV YuNet is the default CPU detector; OpenVINO and TensorFlow RetinaFace
  remain explicit references

Undecided product facts:

- Where this surface sits relative to the Windows virtual-camera prototype —
  whether it becomes the control panel for that output or stays a separate
  self-contained tool — is not yet decided.
- Tracking, recognition, whitelist matching, video-file processing, and
  production streaming are planned, not implemented.

## Brand Commitments

Name: ProjectBlur.

The user made this palette binding for the browser surface:

- `#55FF55` / `#00FF00` — neon green
- `#00CC00` — mid green
- `#006600` — deep green
- `#000000` — true black
- `#1A1A1A` — dark charcoal

The user also made a broadcast/control-room console the binding reference,
inspired by OBS Studio's dock-panel organization but explicitly required not to
resemble it closely.

Interface wording is plain product language, not domain jargon: the user asked
for formal terms on 2026-08-24. One noun per concept throughout - blur,
original, source.

## Evidence on Hand

Real measurements exist and must not be fabricated or restated loosely. From the
2026-07-17 repeated synthetic 640x360 benchmark in `docs/EXPERIMENTS.md`:
YuNet CPU mean 4.571 ms / P95 5.007 ms; OpenVINO RetinaFace AUTO mean 154.133 ms;
TensorFlow RetinaFace CPU mean 557.959 ms. Raw records are in
`artifacts/benchmarks/`.

No accuracy validation, user research, testimonials, pricing, or deployment
history exists. The 30 FPS figure in `PROJECT_CONTEXT.md` is an unverified
target, not a measured result.

## Product Principles

1. **Show the protection, not the plumbing.** The operator's question is whether
   faces are covered right now; everything else is secondary.
2. **Never overstate readiness.** The interface must not imply whitelist
   matching, tracking, or recording that does not exist.
3. **Built for hours, not for a screenshot.** Sustained legibility and low
   visual fatigue outrank first-impression impact.
4. **Glanceable under divided attention.** State must be readable peripherally,
   while the operator is looking at their broadcast.
5. **Privacy is stated plainly.** In-memory processing and metrics-only export
   are facts the interface keeps visible.

## Accessibility & Inclusion

The incumbent surface already carries `aria-live` status, `aria-pressed` view
toggles, semantic landmarks, and visible focus rings; these are a floor to
preserve, not optional. No product-specific standard beyond that has been
established.
