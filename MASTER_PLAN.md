# MASTER_PLAN.md — ProjectBlur

> **ไฟล์นี้คือแผนแม่บท (Single Source of Truth) ของโปรเจกต์**
> งานทุกอย่างให้อ้างอิงไฟล์นี้เป็นหลัก เป็น to-do list ที่ไล่ step การ implement ตั้งแต่ต้นจนจบ
> เมื่อทำงานเสร็จแต่ละข้อ ให้ติ๊ก `[x]` และอัปเดตสถานะเฟส
>
> - อัปเดตล่าสุด: 2026-09-15
> - Branch อ้างอิง: `release/v0.2.0`
> - เอกสารตัดสินใจที่เกี่ยวข้อง: [`docs/DECISIONS.md`](docs/DECISIONS.md) (DEC-010 runtime/EP, **DEC-011 single-model + lightweight**), [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md) (EXP-006), [`perf-report/PERFORMANCE_REPORT.md`](perf-report/PERFORMANCE_REPORT.md)

---

## 1. วิสัยทัศน์และเป้าหมาย (Vision & Goals)

**Desktop App สำหรับเบลอใบหน้าตามหลัก PDPA** รองรับทั้ง **งานวิดีโอ (ไฟล์)** และ **งานถ่ายทอดสด (live streaming / virtual camera)** ในรูปแบบ **Open-source**

ผู้ใช้ดาวน์โหลดไปรันบน **เครื่องของตัวเอง** (local, in-memory, ข้อมูลไม่ออกจากเครื่อง)

ลำดับความสำคัญในการเลือก/ปรับโมเดล Face Detection:
1. **ความแม่นยำในการตรวจจับ (Recall เป็นหลัก)** — หน้าที่ตรวจไม่เจอ = หน้าที่ไม่ถูกเบลอ = ข้อมูลรั่ว
2. **การป้องกันการหลุดเฟรม (no frame drop)** — หน้าที่ขยับเร็วต้องไม่หลุดกรอบเบลอ
3. **ค่า FPS ขณะถ่ายทอดสด** — ต้องลื่นพอสำหรับสตรีมจริง (เป้าหมาย ≥30 fps)

**บริบทเพิ่มเติม:** โปรเจกต์นี้เป็น **วิทยานิพนธ์** จึงต้องผลิตหลักฐานเชิงประจักษ์ (methodology / results / decision) สำหรับรูปเล่มด้วย

---

## 2. กลุ่มผู้ใช้และข้อจำกัด (Users & Constraints)

- ผู้ใช้รันบน **เครื่องตัวเองที่ฮาร์ดแวร์หลากหลายมาก** — ตั้งแต่โน้ตบุ๊ก CPU ล้วน จนถึงพีซีมี GPU แยก → แผนทั้งหมดต้องยึดจุดนี้ ไม่ปรับให้ดีบนเครื่อง dev เครื่องเดียว
- **Open-source + License discipline:** โค้ดหลักเป็น **MIT**; dependency GPL (เช่น `pyvirtualcam`) ต้องแยกเป็น optional extra ห้าม bundle เข้า distribution MIT โดยไม่มีบันทึกการตัดสินใจ
- **ไม่พึ่ง cloud / ไม่เก็บ biometric** — ประมวลผลใน memory, ไม่ retain เฟรม/ภาพโดยตั้งใจ
- เครื่อง dev อ้างอิง: **i7-7700 (4C/8T), จอ 1080p, ไม่มี GPU แยก** (Tier B)

---

## 3. หลักการชี้นำ (Guiding Principles)

1. **Privacy-first / Fail-closed** — เมื่อมีปัญหา (โมเดลโหลดไม่ได้, GPU init ล้ม, detect fail) ต้อง **เบลอไว้ก่อน/หยุดปลอดภัย** ไม่ปล่อยเฟรมดิบ และต้อง fallback ไม่ crash
2. **Recall > FPS** — เกณฑ์ตัดสินโมเดลคือ recall (โดยเฉพาะหน้าเล็ก) FPS เป็นข้อจำกัด ไม่ใช่ตัวชี้ขาด
3. **Measure before optimize** — วัดจริงก่อนเลือกสถาปัตยกรรม (ทำไปแล้วใน perf-report) อย่าเดา
4. **License-aware** — ตรวจ license ของทุก dependency + model weights ก่อนรับเข้า default build
5. **Reproducible & documented** — pin version/git rev/model hash; ทุกการตัดสินใจใหญ่บันทึกเป็น `DEC-xxx`, ทุกการทดลองเป็น `EXP-xxx`
6. **Hot loop ต้องไม่ถูกขวาง** — วง capture→detect→blur→render ห้ามมี overhead ที่ไม่จำเป็น (เช่นบน frontend ห้าม `setState` ต่อเฟรม)

---

## 4. Tech Stack (ล็อกแล้ว)

| ชั้น | เทคโนโลยี | หมายเหตุ |
|---|---|---|
| Build Tool | **Vite + TypeScript** | frontend toolchain ใหม่ |
| UI Framework | **Svelte** | ไม่มี Virtual DOM, เบา, เหมาะกับแอป canvas real-time |
| Backend | **Python + FastAPI + Uvicorn** | คงของเดิม (เหมาะแล้ว ไม่รื้อ) |
| Inference Runtime | **ONNX Runtime** | มาตรฐานกลาง ทุกโมเดลเป็น ONNX (MIT) |
| GPU Acceleration | **DirectML** (`onnxruntime-directml`) | GPU ทุกยี่ห้อบน Windows ไม่ต้องลง CUDA |
| Detector Model | **SCRFD-2.5g** (detection, เลือกโดย EXP-006/DEC-011) + **SFace** (recognition/whitelist) | ONNX ทั้งคู่ · YuNet เหลือเป็น fallback/legacy |
| Desktop Shell | pywebview | คงของเดิม |

> **หมายเหตุเรื่องโมเดล (DEC-011):** ship **โมเดล detection เดียว** ที่ผ่านการ validate — **ไม่ให้ผู้ใช้เลือกโมเดล** (กัน privacy foot-gun: ไม่มี config ไหนทำให้ recall ต่ำกว่าที่ validate ได้เงียบ ๆ) ผู้ใช้ปรับได้แค่ EP (CPU/GPU) + resolution + interval (default ปลอดภัยเสมอ) · YuNet + SFace เป็น default ชั่วคราว, **EXP-006 จะเป็นตัวเลือกโมเดลจริง** (recall-first) แล้ว supersede DEC-005 เมื่อสรุป · "lightweight" นิยามเชิงระบบ (on-device, install เล็ก, CPU-baseline ผ่านเกณฑ์) ไม่ใช่ "โมเดลเล็กสุด"

---

## 5. สถาปัตยกรรมภาพรวม (Architecture)

```
┌─────────────────────────── Desktop App (pywebview) ───────────────────────────┐
│                                                                                │
│  Frontend (Vite + TS + Svelte)              Backend (Python + FastAPI/Uvicorn) │
│  ┌───────────────────────────┐              ┌───────────────────────────────┐ │
│  │ Tabs: Main / Video /       │   HTTP/WS    │ /api/detect  /api/blur         │ │
│  │ Stream / Whitelist /       │◄────────────►│ /api/blur-video /api/stream    │ │
│  │ Settings (EP, res, ...)    │              │ /api/whitelist                 │ │
│  │ hot loop: canvas + rAF     │              │                                │ │
│  │ (imperative, ห้าม setState │              │  Inference: ONNX Runtime       │ │
│  │  ต่อเฟรม)                  │              │   EP: Auto / CPU / DirectML    │ │
│  └───────────────────────────┘              │   ├ YuNet (detect)             │ │
│                                              │   └ SFace (recognition)        │ │
│  Live/Virtual-camera path (Python-owned):    │  Anonymize: OpenCV (blur/pixel)│ │
│  dxcam/mss → YuNet → blur → pyvirtualcam     └───────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────────┘
```

- **Real-time / streaming path** อยู่ฝั่ง Python (dxcam→detect→blur→virtual camera) — ตัด round-trip JS↔Python ต่อเฟรม
- **Inference ทั้งหมดผ่าน ONNX Runtime** โดยเลือก Execution Provider ได้ (Auto/CPU/DirectML) + fail-safe fallback → CPU

---

## 6. เกณฑ์ความสำเร็จ / KPI (Success Criteria)

| ด้าน | เป้าหมาย |
|---|---|
| 🔴 Recall (privacy) | สูงสุดบน **WIDER FACE hard-split** (หน้าเล็ก) ที่ confidence คงที่ |
| ⏱️ Latency | end-to-end ≤ **33 ms/เฟรม** บน Tier B (i7-7700) → ≥30 fps |
| 🎥 Live FPS | ≥ **30 fps** ขณะสตรีม (ด้วย resolution/interval/tracking ที่เหมาะสม) |
| 🧩 No frame drop | หน้าที่ขยับเร็วไม่หลุดกรอบเบลอ (แก้ด้วย tracking + padding) |
| 🛡️ Fail-safe | GPU init ล้ม → fallback CPU อัตโนมัติ ไม่ crash ไม่หยุดเบลอ |
| 📄 Thesis | มีตาราง/กราฟ Pareto recall-vs-latency + recall-vs-resolution + DEC ที่ justify การเลือกโมเดล |

---

## 7. สถานะปัจจุบัน (Current Status — ทำไปแล้ว)

- [x] Backend FastAPI/Uvicorn + endpoints (`/api/detect`, `/api/blur`, `/api/blur-video`, `/api/stream`, `/api/whitelist`)
- [x] Detector default = **YuNet** (ONNX, CPU) + OpenVINO/TensorFlow เป็น reference (optional)
- [x] Whitelist ด้วย **SFace** (ONNX) + alignment
- [x] Virtual camera publisher (`pyvirtualcam`, extra `[virtualcam]`)
- [x] **dxcam** screen capture backend (grab 72.8ms → 0.46ms, ~158×) + `--screen-backend` + `--region`
- [x] **frame-skip detection** `--detection-interval N` (default 1, opt-in) — mean/เฟรม 47.7ms → 20.9ms
- [x] Performance report จริงบน i7-7700 → [`perf-report/`](perf-report/)
- [x] Frontend prototype (HTML/JS single-file) + Dark/Light theme toggle + tabs (Main/Video/Stream/Whitelist/Settings*)
- [x] เอกสารตัดสินใจ: **DEC-010** (ONNX Runtime + EP, *Proposed*) + **EXP-006** (model selection, *Planned*)

> \*แท็บ Settings ยังเป็น WIP (id ซ้ำ `tab-stream`, `data-view="sett"`, ยังไม่มี panel) → จะทำจริงใน Phase 5

---

## 8. Roadmap + Checklist (ไล่ step ตั้งแต่ต้นจนจบ)

สถานะเฟส: ✅ เสร็จ · 🔄 กำลังทำ · ⬜ ยังไม่เริ่ม

### Phase 0 — Baseline & Performance Groundwork ✅
- [x] วัด pipeline จริง หาคอขวด (grab / detect / blur / embed)
- [x] แก้ capture ด้วย dxcam + frame-skip detection
- [x] จัดทำ perf-report (script วัดซ้ำได้ + results.json)

### Phase 1 — Foundation Decisions & Scoping ✅ (เอกสารเสร็จ, รอ accept ด้วยผลวัด)
- [x] กำหนด deployment target = เครื่องผู้ใช้หลากหลาย (hardware tiers A/B/C)
- [x] กำหนด success criteria (recall-first, latency budget ≤33ms Tier B)
- [x] เลือกผู้ท้าชิงโมเดล + runtime strategy → DEC-010, EXP-006
- [x] **ยืนยัน: GPU = DirectML เท่านั้นใน default build, ตัด CUDA/TensorRT ออก** (2026-09-17) — สอดคล้อง DEC-010; onnxruntime-directml เป็น core dep, ไม่มี CUDA/TensorRT provider

### Phase 2 — Benchmark Harness (Speed + Accuracy) 🔄
**Speed harness** — raw ONNX inference: `benchmarks/onnx_inference_benchmark.py` (ใหม่, แยกจาก adapter harness เดิมตามหลัก "keep experiments separate")
- [x] เพิ่ม path **ONNX Runtime** + เลือก EP (CPU / DirectML) ผ่าน EP layer เดิม (`resolve_providers` + fail-safe CPU)
- [x] **ล็อกจำนวนเธรด** ORT (`intra_op` = `--threads`, `inter_op` = 1) เท่ากันทุกโมเดล — *(cv2.setNumThreads เพิ่มตอนทำ end-to-end)*
- [x] บันทึก git rev + SHA-256 ของ weights + hardware/versions อัตโนมัติ (`projectblur.benchmarking`)
- [x] วัด **raw inference** (warmup + steady-state, mean/median/p95/std/fps) — รันจริง YuNet+SFace CPU vs DirectML → 4 artifacts
- [x] วัด **speed** ผู้ท้าชิงครบ: YuNet, SCRFD (500m/2.5g/10g), RetinaFace (mv0.25/mv0.50/ResNet50) × CPU/DirectML @640² → ตารางใน EXP-006 (18 artifacts)
- [x] เขียน **ONNX adapter (decode/NMS)** ของ **SCRFD** — `src/projectblur/detection/scrfd_detector.py` (ORT + EP layer, decode 3 strides + NMS, conform `detect()` contract, validate A/B ชนะ YuNet); RetinaFace ยังไม่ทำ
- [ ] วัด **end-to-end (fit+detect)** — *gate กับ Phase 4 (เดินสาย adapter ผ่าน ORT); raw inference พอสำหรับเทียบความเร็วโมเดลก่อน*

**Accuracy harness** — `benchmarks/widerface_accuracy_benchmark.py` (privacy-safe)
- [x] สคริปต์รันบน **WIDER FACE** val (`models/widerface/`, git-ignore, ไม่ commit ภาพ); parse GT + ignore `invalid`, IoU matching, detect ที่ `--max-edge` เท่า pipeline
- [x] **Recall @ confidence** + **recall แยกตามขนาดหน้า** (small/medium/large) + **confidence sweep** — วัด YuNet แล้ว (OpenCV adapter)
- [x] output **ตัวเลขรวมเท่านั้น** ไม่มีภาพ/อัตลักษณ์ → เซฟ `artifacts/benchmarks/`
- [ ] **AP ต่อ Easy/Med/Hard split ทางการ** — ยังไม่ทำ (ต้องใช้ `.mat` subset + official toolkit); ใช้ size-stratified recall เป็น proxy ก่อน
- [x] วัด accuracy ผู้ท้าชิง: **SCRFD (500m/2.5g/10g) full val เสร็จ** (edge640) → ตาราง EXP-006; RetinaFace ข้าม (ResNet50 เกินงบ CPU, SCRFD เหนือ MobileNet)

### Phase 3 — Model Evaluation & Selection 🔄 (หลักฐานวิทยานิพนธ์)
- [x] รัน accuracy harness (YuNet + SCRFD×3) บน WIDER val @edge640 (Tier B)
- [x] รัน speed harness (raw ORT) YuNet + SCRFD×3 × CPU/DirectML (Tier B)
- [x] **เลือกโมเดล: SCRFD-2.5g** ตาม rubric recall-first ภายในงบ → บันทึก **DEC-011** + supersede DEC-005
- [ ] รัน tier A (โน้ตบุ๊ก CPU) / C (GPU) — ยังไม่มีเครื่อง
- [x] **recall-vs-resolution sweep** ของ SCRFD-2.5g → default: **CPU input 480 (40fps), GPU input 640 (99fps)**; 320 ตัดทิ้ง (recall หน้าเล็กพัง) → ปิด caveat DEC-011
- [~] **ข้อมูลกราฟ** สำหรับรูปเล่ม: `artifacts/charts/detector_pareto_recall_vs_latency.csv` + `scrfd2.5g_recall_vs_resolution.csv` (พร้อม plot) — เรนเดอร์เป็นรูปยังไม่ทำ (ไม่มี matplotlib, ไม่ลง dependency เองตอนนี้)
- [ ] official WIDER Easy/Med/Hard AP (ยังใช้ size-stratified recall เป็น proxy)

### Phase 4 — Inference Runtime: ONNX Runtime + EP Layer 🔄
- [x] เพิ่ม dependency: `onnxruntime` (non-win32) + `onnxruntime-directml` (win32) เป็น core dep พร้อม platform marker, MIT — ติดตั้งแล้ว (v1.24.4) ยืนยัน EP = `['DmlExecutionProvider','CPUExecutionProvider']`
- [x] สร้าง **abstraction เลือก EP**: `Auto`/`CPU`/`GPU(DirectML)` — `src/projectblur/inference/execution_providers.py` (`resolve_providers`, `describe`, `create_session`)
- [x] Detect provider ด้วย `onnxruntime.get_available_providers()` (ไม่เขียน logic ตรวจฮาร์ดแวร์เอง) — บนเครื่องนี้เจอ `DmlExecutionProvider`
- [x] **fail-safe**: preference ที่ใช้ไม่ได้/GPU ล้ม → resolve เป็น CPU เสมอ (list ลงท้ายด้วย CPU), `create_session` retry CPU, ไม่ raise
- [x] API `GET /api/execution-providers` + เดินสายหน้า **Settings** ให้โชว์ provider จริง (active/available/gpu)
- [x] Unit test: EP resolution + fallback (offline, mock) — 12 เทสต์ผ่าน (รวมชุดเป็น 173 ผ่านหมด)
- [x] **เดินสาย detection ผ่าน ORT จริง** — **SCRFD-2.5g** (`SCRFDDetector`) เป็น default ทั้ง `web/app.py` (`build_detector`, health=`insightface-scrfd`), `virtual_camera_cli.py`, และ `VirtualCameraSession` · adaptive input_size (CPU 480 / GPU 640 ผ่าน `recommended_input_size`) · env `PROJECTBLUR_SCRFD_MODEL`/`_INPUT_SIZE`/`_CONFIDENCE` · desktop.py ชี้โมเดล bundle · 190 เทสต์ผ่าน (อัปเดต default test → SCRFD)
- [x] **fail-safe ระดับ runtime**: `SCRFDDetector._session_run` จับ GPU ล้มระหว่าง inference (เช่น DirectML "device suspended" 887A0005) → rebuild session บน CPU + retry ครั้งเดียว, เฟรมต่อไปอยู่ CPU (ไม่ crash, ไม่ retry storm) — เจอจริงตอนเทสต์ + มี unit test 2 ตัว
- [ ] **SFace (recognition) ยังรันบน OpenCV** — ย้ายผ่าน ORT ทีหลังได้ (ไม่เร่งด่วน; whitelist มี track-cache แล้ว)

### Phase 5 — Frontend Rebuild (Vite + TS + Svelte) 🔄
- [x] Scaffold โปรเจกต์ **Vite + TypeScript + Svelte** ที่ `frontend/` (`package.json`, `vite.config.ts`, `svelte.config.js`) — build ผ่าน (Vite v8.3.0, 0 vulnerabilities)
- [x] วางโครง Svelte จริง: app shell + tabs (Main/Video/Stream/Whitelist/Settings), typed API client (`lib/api.ts`), shared state (`lib/state.svelte.ts`), theme system (neon dark + light) — `npm run check` 0 errors/0 warnings, build ผ่าน
- [x] **Main (Live) view** ทำงานจริง: capture camera/screen → `POST /api/detect` → เบลอบน canvas (gaussian/pixelate/solid) + padding + hold-to-show-original + fail-safe
- [x] **Settings panel** ใช้งานได้ (resolution, method, strength, padding, whitelist, EP selector) — EP ยังไม่เดินสาย backend (รอ Phase 4)
- [x] **hot loop แบบ imperative** (render loop `requestAnimationFrame` แยกจาก detection loop async, ไม่มี `setState` ต่อเฟรม)
- [x] Dark/Light theme + a11y ในระบบ component (0 a11y warnings)
- [x] Dev proxy `/api` + `/health` → `127.0.0.1:8000` (`vite.config.ts`)
- [x] ย้ายเนื้อหาจริงของ **Video / Stream / Whitelist** เป็น Svelte components เต็มรูปแบบ → เชื่อม `/api/blur-video` (อัปโหลด+ดาวน์โหลด), `/api/stream` (start/stop + poll stats), `/api/whitelist` (list/enrol/toggle/remove); `npm run check` 0/0, build ผ่าน
- [x] เชื่อม build output กับ FastAPI/pywebview (prod, **one-process**): `npm --prefix frontend run build` → FastAPI serve `frontend/dist` ที่ `/` (fallback legacy static ถ้ายังไม่ build) + mount `/assets` + `/favicon.svg`; `PROJECTBLUR_FRONTEND_DIST` override + desktop.py setdefault · smoke test ผ่าน (`/`,`/assets/*`,`/favicon.svg`,`/health`,`/api/*` = 200) ไม่มี Vite proxy = ไม่มี 502
- [ ] (deferred โดยตั้งใจ, 2026-09-17) เบลอด้วย **WebGL/WebGPU** + Web Worker/OffscreenCanvas — **ยังไม่ทำ** จะหยิบมาพิจารณาเฉพาะเมื่อเจอปัญหา browser FPS จริง (ปัจจุบัน canvas 2D + rAF ลื่นพอ)

### Phase 6 — Live Pipeline Hardening (Recall + No-Drop + FPS) 🔄
- [x] **Tracking** (IOU, lightweight) — `src/projectblur/pipeline/tracking.py` (`IouTracker`, greedy IOU match, aging, no id reuse) — 9 เทสต์
- [x] **Whitelist decision cache** — `src/projectblur/pipeline/whitelist_gate.py` (`TrackedWhitelistGate`): embed SFace ต่อ track ไม่ใช่ต่อเฟรม, **bounded reverify** (re-embed ทุก N detection frames กัน privacy staleness), fail-closed — 8 เทสต์
  - เดินสายครบ: `anonymize_high_resolution_frame(whitelist_gate=...)` → publish loop → `AnonymizationSettings.whitelist_reverify_interval` → `StreamConfig` → web `POST /api/stream` + CLI `--whitelist-reverify-interval`
  - **opt-in, default 0** (= embed ทุกเฟรมเหมือนเดิม) เพื่อคงพฤติกรรมเดิมและ privacy-first
  - รวมชุดเทสต์เป็น **190 ผ่านหมด**
- [x] **Shared detector (web ‖ stream)** — `stream_detector_factory`: SCRFD (ORT `run()` thread-safe) ใช้ instance เดียวร่วม web+stream → เหลือ DirectML session เดียว (ลด GPU crash + memory + contention); backend อื่นยังแยก instance
- [x] **Multi-thread publish pipeline** (producer/consumer) — `publish_anonymized_stream`: thread ประมวลผล (fit+detect+blur) แยกจาก sender ที่ส่งด้วย cadence คงที่ (repeat-last) → OBS ได้ stream สม่ำเสมอแทนที่จะกระตุกตามเวลา detect · fail-closed คงเดิม (sink thread เดียว, error→black→raise) · 191 เทสต์ผ่าน (+ เทสต์ยืนยัน detect รันคนละ thread)
  - ⚠️ *caveat*: cadence จริงถูกจำกัดด้วย **Windows `Event.wait` granularity ~15.6ms** (เหมือน EXP-005) + **GIL/CPU contention** ตอน processor หนักบน CPU → บน CPU ล้วนได้ ~20fps, บน GPU (CPU เบา) เข้าใกล้ target · ดีกว่า serial loop เดิมที่ cadence ตกตามเวลา processing
  - ✅ *แก้แล้ว 2026-09-28 (EXP-007)*: sender ใช้ deadline + `time.sleep` แทน `Event.wait`, processor รอเฟรมด้วย Condition, sink ส่ง NV12 → send 21.5→30 FPS; GPU ~30 unique FPS; CPU ล้วนยัง ~21 (ติดที่ SCRFD)
- [ ] Padding/expansion อัตโนมัติเมื่อ interval สูง (กันหน้าหลุดตอนขยับเร็ว) — ยังไม่ทำ
- [ ] วัดผลสด + อัปเดต perf-report — วัดบนเครื่องนี้ไม่ได้ (ไม่มีกล้อง/สตรีมจริงในสภาพแวดล้อมนี้) วิธีวัด: A/B `mean_processing_ms` ด้วย `--whitelist --whitelist-reverify-interval {0 vs 8}` บนคลิปที่มีใบหน้าคงอยู่

### Phase 7 — Packaging & Distribution (Open-source Desktop) ⬜
- [x] **ตัดสินใจ (2026-09-17): SCRFD licence — ปล่อยผ่าน/deferred** โมเดล SCRFD-2.5g (InsightFace) เป็น **non-commercial research only** ซึ่ง**ใช้ได้กับวิทยานิพนธ์** (เป็น non-commercial research พอดี) จึงไม่บล็อกงานตอนนี้ · ⚠️ ถ้าจะ **แจกจ่าย public/commercial ในอนาคต** ต้องกลับมาแก้ (หา licence redistribute ได้ / เทรนเอง / โหลด first-run + consent / fallback YuNet) — ดู DEC-011
- [~] Bundle desktop ด้วย PyInstaller (pywebview) — **test build สำเร็จ**: `release/ProjectBlur-v.0.2.0.exe` (onefile 139MB, bundle SPA+SCRFD-2.5g+YuNet+SFace+onnxruntime-directml+pyvirtualcam) + `.sha256` · spec = `packaging/projectblur.spec` (console=True ชั่วคราวสำหรับ debug → ปิดตอน release) · ยังเหลือ: prepare-model scripts (SCRFD URL+SHA), ทดสอบรันจริงบนเครื่องผู้ใช้, ปิด console
- [ ] จัดการ dependency GPU/DirectML เป็น optional; ตรวจ license ทุกตัว (core = MIT)
- [x] แยก `pyvirtualcam` (GPL) เป็น extra ชัดเจน (`[virtualcam]` ใน pyproject, ไม่อยู่ใน core deps) ไม่ bundle เข้า MIT build
- [ ] เขียน user docs / README (การติดตั้ง, การเลือก CPU/GPU, ข้อจำกัด)
- [x] Housekeeping: `pyproject.toml` + FastAPI app version → **0.2.0**; git-ignore + untrack `*.egg-info/` (generated)
- [ ] ตั้ง release + CI ให้ครอบ frontend build ด้วย

### Phase 8 — Thesis Documentation ⬜
- [ ] บท **Methodology**: hardware tiers, versions, นิยาม metric, การคุมเธรด/EP, reproducibility, dataset (WIDER FACE)
- [ ] บท **Results**: ตาราง recall/AP ต่อ split, latency/FPS ต่อ tier ต่อ EP, กราฟ Pareto + recall-vs-resolution
- [ ] บท **Decision**: rubric + เกณฑ์ตัดสิน (recall-hard สูงสุด ภายใต้ latency budget) อ้าง DEC-010
- [ ] บท **Threats to validity**: thermal เครื่อง dev, domain gap WIDER↔สตรีมจริง, recall บนหน้าจริงยังไม่ครบ

---

## 9. ความเสี่ยง & Out-of-Scope

**ความเสี่ยงที่ต้องเฝ้าระวัง**
- 🔴 **DirectML crash แบบ native (segfault, exit 139)** — เจอจริงตอนเทสต์: SCRFD/onnxruntime บน DirectML GPU suspend/removed ระหว่างใช้งานจริง (โดยเฉพาะ session ซ้อน: web + stream thread) → **crash ระดับ C++ ที่ Python try/except จับไม่ได้** ทำให้ทั้ง server ดับ. Python fallback (`_session_run` → CPU) กันได้แค่ error ที่ recoverable ไม่กัน segfault. **ทางแก้เฉพาะหน้า:** `PROJECTBLUR_EXECUTION_PROVIDER=cpu`. **ทางแก้ถาวรที่ต้องตัดสินใจ:** (ก) default เป็น CPU + GPU เป็น opt-in, หรือ (ข) รัน inference ใน subprocess ให้ crash ไม่ล้ม server, หรือ (ค) ใช้ detector instance เดียวร่วมกัน (เลี่ยง DirectML session ซ้อน) — กระทบ DEC-010/DEC-011 GPU strategy
- Frame-skip แลกความสดของ detection กับความเร็ว → หน้าขยับเร็วอาจหลุด (บรรเทาด้วย tracking + padding, default interval = 1)
- เครื่อง dev i7-7700 มี thermal throttling + มีโปรแกรมอื่น → คุมตัวแปรตอน benchmark
- Domain gap: WIDER FACE ≠ สภาพสตรีมจริง (CCTV/เวที) → รายงานเป็น limitation

**Out-of-Scope (ตัดออกเพื่อกันบานปลาย)**
- ❌ Bundle CUDA/cuDNN เข้า installer (ใหญ่/เปราะ/license) → ใช้ DirectML แทน
- ❌ รองรับทุก backend GPU ให้สมบูรณ์ → เอา CPU + DirectML หนึ่งเส้นทาง ที่เหลือ experimental
- ❌ Multi-GPU / per-GPU tuning
- ❌ Cloud/remote inference (ขัดหลัก local privacy)

---

## 10. Thesis Deliverables Mapping

| Phase | ผลผลิตสำหรับรูปเล่ม |
|---|---|
| 1 | เกณฑ์เลือกโมเดล + DEC-010/EXP-006 (Methodology ตอนต้น) |
| 2–3 | ตาราง/กราฟ benchmark, Pareto recall-vs-latency (Results) |
| 3 | rubric + การตัดสินใจเลือกโมเดล (Decision) |
| 4–6 | สถาปัตยกรรม EP + tracking + ผลวัดหลังปรับ (System design + Results) |
| 8 | รวมเป็นบท Methodology / Results / Decision / Limitations |

---

## 11. References

- [`docs/DECISIONS.md`](docs/DECISIONS.md) — DEC-002 (FastAPI prototype), DEC-010 (ONNX Runtime + EP)
- [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md) — EXP-006 (model selection across tiers/EP)
- [`perf-report/PERFORMANCE_REPORT.md`](perf-report/PERFORMANCE_REPORT.md) — ผลวัดจริงบน i7-7700 + สคริปต์
- `benchmarks/retinaface_backend_benchmark.py` — speed harness (ต่อยอด Phase 2)
- WIDER FACE — public dataset สำหรับ accuracy (ไม่ commit ภาพ)


