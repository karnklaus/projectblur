# ProjectBlur — รายงานวิเคราะห์ประสิทธิภาพ (FPS) ของ Virtual Camera Pipeline

> วัดจริงด้วย `perf-report/measure_pipeline.py` (synthetic frames เท่านั้น ไม่มีภาพใบหน้าจริง
> ตามกฎความเป็นส่วนตัวของ repo) ข้อมูลดิบอยู่ใน `perf-report/results.json`

## 1. สภาพแวดล้อมที่วัด

| รายการ | ค่า |
| --- | --- |
| CPU | Intel i7-7700 (Kaby Lake) — 4 คอร์ / 8 เธรด |
| OS | Windows 11 (10.0.26100) |
| Python | 3.13.14 |
| OpenCV | 5.0.0 (`cv2.getNumThreads() = 8`) |
| NumPy | 2.4.6 |
| จอที่จับภาพ | 1920×1080 |
| Detector | YuNet (OpenCV FaceDetectorYN), conf=0.6 |
| วิธีวัด | warmup 5 + วัด 60 รอบ ต่อสเตจ, รายงาน mean / p95 |
| Git | `f697110` |

> หมายเหตุ: ตัวเลขเป็นการวัดรอบเดียวบนเครื่อง dev ที่อาจมีโปรแกรมอื่นรันอยู่ ค่า p95/max
> สูงกว่า mean พอควร สะท้อนความแปรปรวนจากการแย่งคอร์และ background load ให้ใช้เป็น
> "ลำดับความสำคัญของคอขวด" มากกว่าตัวเลขสัมบูรณ์

## 2. ผลวัดรายสเตจ (เวลาต่อ 1 เฟรม)

| สเตจ | mean (ms) | p95 (ms) | หมายเหตุ |
| --- | ---: | ---: | --- |
| **grab หน้าจอ + BGRA→BGR @1080p** | **72.8** | 95.6 | mss (GDI BitBlt) — แพงที่สุด |
| fit_to_output 1080p→720p | 6.8 | 10.7 | resize ก่อน detect/blur |
| fit_to_output 1080p→540p | 2.1 | 4.5 | |
| **detect YuNet 640×360** (edge=640) | **34.9** | 50.7 | ค่า default |
| detect YuNet 480×270 (edge=480) | 25.5 | 41.5 | |
| detect YuNet 320×180 (edge=320) | 10.5 | 18.8 | เร็วขึ้น ~3.3× |
| blur gaussian(45) 720p, 2 หน้า | 14.4 | 19.7 | |
| blur **pixelate** 720p, 2 หน้า | 4.2 | 6.5 | ถูกกว่า gaussian ~3.4× |
| **SFace embed (whitelist) ต่อ 1 หน้า** | **39.4** | 61.0 | คูณตามจำนวนหน้า ทุกเฟรม |

## 3. ผลวัดแบบรวมทั้ง pipeline (single-thread) → เพดาน FPS

| สถานการณ์ | mean (ms) | FPS (mean) | FPS (p95) |
| --- | ---: | ---: | ---: |
| 720p / edge=640 / gaussian (default) | 74.0 | **13.5** | 9.9 |
| 720p / edge=640 / gaussian **+ whitelist** | 160.3 | **6.2** | 4.5 |
| 720p / edge=480 / gaussian | 63.5 | 15.7 | 11.0 |
| 960×540 / edge=480 / gaussian | 68.6 | 14.6 | 7.7 |
| 960×540 / edge=320 / **pixelate** | 46.4 | **21.6** | 9.6 |

> ตัวเลขนี้รวม grab ไว้ด้วยเพื่อดูภาพรวม แต่ในระบบจริง grab แยกเธรดอยู่แล้ว (ดูข้อ 4)

## 4. วิเคราะห์คอขวด — เวลาไปอยู่ที่ไหน

ระบบจริงมีสถาปัตยกรรม producer/consumer: เธรดจับภาพผลิตเฟรม ส่วนเธรดหลักประมวลผล
FPS ที่ได้จริง ≈ `min(อัตราจับภาพ, อัตราประมวลผล)`

**อัตราจับภาพ (producer)** — grab @1080p = 72.8 ms → **~13.7 เฟรม/วินาที**
**อัตราประมวลผล (consumer, ไม่รวม grab เพราะแยกเธรด)** = fit(6.8) + detect(34.9) + blur(14.4)
≈ 56 ms → **~18 เฟรม/วินาที**

### ข้อสรุปสำคัญ (แยกตามแหล่งภาพ)

**A. ถ้าใช้ Screen source → คอขวดคือ "การจับภาพหน้าจอ" (72.8 ms)**
grab แยกเธรดอยู่แล้ว แต่ผลิตได้แค่ ~13.7 fps ต่อให้ประมวลผลเร็วแค่ไหนก็ไม่เกินนี้
ต้นเหตุคือ `mss` ใช้ GDI `BitBlt` ซึ่งช้าบน Windows สมัยใหม่

**B. ถ้าใช้ Camera source → คอขวดคือ "detect + blur" (~50 ms)**
กล้องส่งเฟรมมาที่ ~30 fps ด้วยฮาร์ดแวร์ (read ถูกกว่า grab มาก) คอขวดย้ายมาที่การประมวลผล
ตรงนี้ **detection (35 ms) ครองเวลามากสุด**

**C. Whitelist คือตัวถ่วงที่หนักสุดถ้าเปิด** — SFace embed 39.4 ms/หน้า/เฟรม
เปิด whitelist ที่ 2 หน้า = +80 ms/เฟรม ทำให้ 13.5 → 6.2 fps เพราะยังไม่มี tracking/decision cache

## 5. ตอบคำถาม: multi-thread ช่วยไหม? (อิงตัวเลขจริง)

| กรณี | multi-thread ช่วยไหม | เหตุผลจากผลวัด |
| --- | --- | --- |
| **Screen source** | **ช่วยน้อย/แทบไม่ช่วย** | grab แยกเธรดแล้วและเป็นเพดานที่ 13.7 fps การเพิ่มเธรดฝั่งประมวลผล (ทำได้ 18 fps อยู่แล้ว) ไม่ทำให้ producer ผลิตเร็วขึ้น ต้อง**แก้ที่ grab** ก่อน |
| **Camera source** | **ช่วยได้จริง** | detect(35) กับ blur(14) แยกสเตจให้ทำคู่ขนานได้ throughput ขยับจาก `detect+blur` เป็น `max(detect, blur)` |

**ข้อควรระวังที่ยืนยันจากเครื่องนี้:** `cv2.getNumThreads() = 8` บน CPU 8 เธรด แปลว่า
OpenCV/YuNet ใช้ทุกคอร์ต่อ 1 ออปอยู่แล้ว การเพิ่ม Python pipeline thread ให้ detect กับ blur
รันพร้อมกันจะเกิด **oversubscription** (แย่งคอร์กันเอง) ผลจริงจึงได้น้อยกว่า 2× ตามทฤษฎี
→ multi-thread จึง **ไม่ใช่ทางแรกที่ควรทำ**

## 6. คำแนะนำ เรียงตามผลตอบแทน (ROI)

### ลำดับ 1 — ถ้าสตรีมหน้าจอ: เปลี่ยนวิธีจับภาพ (ได้ผลมากสุด)
- **จับเป็น region เล็กลง** แทนเต็มจอ (ScreenSource รองรับ `region` อยู่แล้ว) — grab แปรผันตามพื้นที่
- **เปลี่ยนจาก mss (GDI BitBlt) → DXGI Desktop Duplication** (เช่นไลบรารี `dxcam`)
  โดยทั่วไปเร็วกว่าหลายเท่า (มักต่ำกว่า ~10 ms) จะปลดเพดาน 13.7 fps ทันที
- คาดผล: grab 72 ms → <10 ms ⇒ producer >60 fps, เพดานย้ายไปที่ประมวลผล (~18 fps)

### ลำดับ 2 — ลดงาน detection (คอขวดฝั่งประมวลผล อันดับ 1)
- **frame-skip**: detect ทุก N เฟรม (เช่น 3) แล้วใช้กรอบเดิมระหว่างนั้น
  amortize 34.9 → ~12 ms ⇒ loop ~33 ms ⇒ **~30 fps** (สำหรับกล้อง) — คุ้มสุดในเชิงโค้ด
- หรือ **ลด `--detection-max-edge`**: 640→480 (−10 ms) หรือ 320 (−24 ms)

### ลำดับ 3 — ปิด/แคช whitelist
- ถ้าไม่จำเป็น **ปิด whitelist** (ค่า default ปิดอยู่แล้ว) → คืนมา ~80 ms/เฟรม
- ถ้าต้องใช้ ให้ทำ **decision cache ตาม track id** (ตามแผนใน PROJECT_CONTEXT) เพื่อไม่ embed ซ้ำทุกเฟรม

### ลำดับ 4 — ลดต้นทุน blur
- ใช้ `--method pixelate` (4.2 ms) แทน gaussian (14.4 ms) หรือลด `--blur-strength`

### ลำดับ 5 — multi-thread pipeline (ทำหลังข้อ 1–2)
- แยกเป็น 3 สเตจ `capture → detect → blur+send` (เส้นตรง เฟรมเรียงลำดับ)
- ต้องใช้ **detector คนละ instance ต่อเธรด** (FaceDetectorYN แชร์ข้ามเธรดไม่ได้)
- ควรลอง `cv2.setNumThreads()` ให้ต่ำลง (เช่น 2–4) เพื่อลด oversubscription แล้ววัดเทียบ

## 7. ค่าที่แนะนำให้ลองทันที (ไม่แตะโค้ด)

```powershell
# กล้อง: ลด detection + ใช้ pixelate
python -m projectblur.virtual_camera_cli --source camera --device 0 `
  --width 1280 --height 720 --detection-max-edge 480 --method pixelate

# หน้าจอ (ก่อนแก้ grab): ลดทุกอย่างเพื่อให้ลื่นที่สุดเท่าที่ mss ไหว
python -m projectblur.virtual_camera_cli --source screen --monitor 1 `
  --width 960 --height 540 --detection-max-edge 320 --method pixelate
```

## 8.5 ผลหลังลงมือแก้ (ข้อ 1 dxcam + ข้อ 2 frame-skip)

ทั้งสองข้อถูก implement แล้ว วัดซ้ำบนเครื่องเดิม:

### ข้อ 1 — เปลี่ยนวิธีจับภาพหน้าจอ (dxcam DXGI, fallback mss อัตโนมัติ)

| backend | grab @1080p (mean) | คืนสี | หมายเหตุ |
| --- | ---: | --- | --- |
| mss (เดิม) | 72.8 ms | ต้อง cvtColor | เพดาน ~13.7 fps |
| **dxcam (ใหม่)** | **0.46 ms** | BGR ตรง ๆ | เร็วขึ้น **~158×** |

ผล: การจับภาพ **หมดสภาพการเป็นคอขวด** เพดาน FPS ย้ายไปที่การประมวลผลแทน
(dxcam คืน `None` เมื่อจอไม่เปลี่ยน → ไม่ประมวลผลเฟรมซ้ำ ประหยัด CPU เพิ่ม)

### ข้อ 2 — frame-skip detection (`--detection-interval N`, opt-in, default 1)

วัด end-to-end จริง (dxcam + YuNet + blur, 720p) — ใช้ `mean_processing_ms` เป็นตัวชี้วัด
เพราะ published/วินาที บนจอนิ่งจะต่ำตามอัตราที่จอเปลี่ยน ไม่ใช่เพดานประมวลผล:

| config | mean/เฟรม | เพดานประมวลผล (1000/mean) |
| --- | ---: | ---: |
| interval=1 gaussian edge=640 (default) | 47.7 ms | ~21 fps |
| **interval=3** gaussian edge=640 | **20.9 ms** | **~48 fps** |
| interval=3 pixelate edge=480 | 16.9 ms | ~59 fps |

frame-skip ตัดเวลา detect ออกไป ~2 ใน 3 เฟรม → mean ลดจาก 47.7 → 20.9 ms (**~2.3×**)

### สรุปผลรวม (screen source, 720p)
- **ก่อน**: ~13.7 fps (ติดที่ grab ของ mss)
- **หลัง (default)**: ~21 fps (grab ไม่ใช่คอขวดแล้ว)
- **หลัง (interval=3)**: ~48 fps — เกิน 30 fps เป้าหมายแล้ว

> ⚠️ **ข้อควรระวังด้านความเป็นส่วนตัว (frame-skip):** ระหว่างเฟรมที่ข้าม detect ระบบใช้
> "กรอบหน้าเดิม" หน้าที่ขยับเร็วอาจหลุดออกนอกกรอบเบลอชั่วคราวได้ จึงตั้ง **default = 1
> (เบลอทุกเฟรมเหมือนเดิม)** และเปิดใช้เป็น opt-in เท่านั้น แนะนำ N น้อย (2–3) + เพิ่ม
> `--padding-ratio` เมื่อเปิด ทางแก้ถาวรคือ tracking (ตามแผนใน PROJECT_CONTEXT)

### วิธีใช้
```powershell
# หน้าจอ: dxcam อัตโนมัติ + ข้าม detect ทุก 3 เฟรม
python -m projectblur.virtual_camera_cli --source screen --monitor 1 --detection-interval 3

# จับเฉพาะบางส่วนของจอ (เร็วขึ้นอีก)
python -m projectblur.virtual_camera_cli --source screen --region 0,0,1280,720 --detection-interval 3
```

## 8.6 สิ่งที่แก้ในโค้ด
- `src/projectblur/ingestion/screen_source.py` — เพิ่ม backend `dxcam`/`auto`/`mss` + region
- `src/projectblur/pipeline/high_resolution.py` — พารามิเตอร์ `reuse_targets` (fast path)
- `src/projectblur/pipeline/virtual_camera.py` — พารามิเตอร์ `detection_interval` + logic ข้ามเฟรม
- `src/projectblur/pipeline/session.py`, `virtual_camera_cli.py` — เดินสาย config + CLI flags
- `requirements.txt`, `pyproject.toml` — เพิ่ม `dxcam` (MIT, Windows) เป็น optional
- เทสต์ใหม่ใน `tests/pipeline/` (ทั้งหมด 161 เทสต์ผ่าน)

## 8. สรุปผู้บริหาร

- **คอขวดเดิมต่างกันตามแหล่งภาพ**: screen = การจับภาพ (mss 72 ms), camera = detection (35 ms)
- **whitelist ทำ FPS ตกครึ่งหนึ่ง** เพราะ embed ทุกหน้า ทุกเฟรม (ยังไม่มี cache)
- ✅ **แก้ข้อ 1 (dxcam) + ข้อ 2 (frame-skip) แล้ว** — screen: ~13.7 → ~21 fps (default),
  ~48 fps (interval=3); การจับภาพหมดสภาพคอขวด
- **ที่เหลือ**: ปิด/แคช whitelist, pixelate, และ multi-thread pipeline (ช่วยเฉพาะฝั่งกล้อง
  เพราะ CPU ถูกใช้เต็ม 8 เธรดต่อออปแล้ว) ยังทำได้เพิ่มถ้าต้องการดันให้เกิน 30 fps ที่ default
