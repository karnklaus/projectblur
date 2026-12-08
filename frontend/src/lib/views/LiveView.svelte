<script lang="ts">
  import { onDestroy } from 'svelte'
  import { EMOJIS, settings, readouts } from '../state.svelte'
  import { applyPreset, currentPresetId, PRESETS } from '../presets'
  import { detectFrame } from '../api'
  import type { Box } from '../types'

  /** A face kept across detection rounds, in normalized 0..1 frame coordinates. */
  interface Track {
    x1: number
    y1: number
    x2: number
    y2: number
    authorized: boolean
    /** performance.now() of the last detection round that saw this face. */
    lastSeen: number
  }

  /** Minimum overlap for a new box to continue an existing track. */
  const MATCH_IOU = 0.3
  /** Fail-safe: hide the frame when no detection has succeeded for this long. */
  const FAIL_SAFE_MS = 2000
  /** Fail-safe: long edge, in pixels, the hidden frame is reduced to. */
  const FAIL_SAFE_EDGE = 32
  /** Emoji method: the face under the sticker is pixelated to at most this many blocks across. */
  const EMOJI_BASE_BLOCKS = 6

  // Refs (assigned by bind:this).
  let videoEl: HTMLVideoElement | undefined
  let outputCanvas: HTMLCanvasElement | undefined
  let captureCanvas: HTMLCanvasElement | undefined
  let pixelCanvas: HTMLCanvasElement | undefined

  // Reactive UI bits.
  let running = $state(false)
  let showOriginal = $state(false)
  let errorMsg = $state('')

  // Hot-loop state kept OUT of reactivity so it never triggers re-renders.
  let stream: MediaStream | null = null
  let tracks: Track[] = []
  let lastDetectOk = 0
  let rafId = 0
  let detectRunning = false
  let frameStamps: number[] = []

  async function startCamera() {
    await start({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false }, 'Camera', false)
  }

  async function startScreen() {
    await start({ video: true, audio: false }, 'Shared screen', true)
  }

  async function start(constraints: MediaStreamConstraints, label: string, isScreen: boolean) {
    stop()
    errorMsg = ''
    try {
      stream = isScreen
        ? await navigator.mediaDevices.getDisplayMedia(constraints)
        : await navigator.mediaDevices.getUserMedia(constraints)
    } catch (err) {
      errorMsg = `Could not start ${label.toLowerCase()}: ${(err as Error).message}`
      return
    }
    if (!videoEl) return
    videoEl.srcObject = stream
    await videoEl.play().catch(() => {})
    running = true
    readouts.source = label
    readouts.status = 'Blurring'
    tracks = []
    lastDetectOk = 0
    frameStamps = []
    // If the user stops sharing from the browser UI, tear down cleanly.
    stream.getVideoTracks()[0]?.addEventListener('ended', stop)
    rafId = requestAnimationFrame(renderFrame)
    void detectionLoop()
  }

  function stop() {
    running = false
    detectRunning = false
    cancelAnimationFrame(rafId)
    stream?.getTracks().forEach((t) => t.stop())
    stream = null
    tracks = []
    lastDetectOk = 0
    if (videoEl) videoEl.srcObject = null
    readouts.status = 'No source'
    readouts.source = 'None'
    readouts.facesBlurred = '--'
    readouts.fps = '--'
  }

  function reducedSize(vw: number, vh: number): { w: number; h: number } {
    const maxEdge = settings.resolution
    const scale = Math.min(1, maxEdge / Math.max(vw, vh))
    return { w: Math.max(1, Math.round(vw * scale)), h: Math.max(1, Math.round(vh * scale)) }
  }

  // Detection runs as fast as the backend allows, independent of the render loop,
  // so detector latency never stalls the on-screen frame rate.
  async function detectionLoop() {
    if (detectRunning) return
    detectRunning = true
    while (detectRunning && videoEl && captureCanvas) {
      const vw = videoEl.videoWidth
      const vh = videoEl.videoHeight
      if (!vw || !vh) {
        await sleep(50)
        continue
      }
      const { w, h } = reducedSize(vw, vh)
      captureCanvas.width = w
      captureCanvas.height = h
      const cctx = captureCanvas.getContext('2d')
      if (!cctx) break
      cctx.drawImage(videoEl, 0, 0, w, h)
      try {
        const blob = await toBlob(captureCanvas)
        const { data, serverMs } = await detectFrame(
          blob,
          settings.whitelistEnabled,
          settings.minConfidence,
        )
        lastDetectOk = performance.now()
        updateTracks(data.boxes, data.width, data.height, lastDetectOk)
        readouts.facesBlurred = data.faces_detected - data.faces_authorized
        readouts.status = `Blurring · ${serverMs.toFixed(0)} ms detect`
        errorMsg = ''
      } catch (err) {
        // Keep the last tracks (no linger expiry without a fresh result) and keep
        // blurring; surface the error. The frame-level fail-safe is in renderFrame.
        errorMsg = (err as Error).message
        await sleep(200)
      }
    }
    detectRunning = false
  }

  function renderFrame() {
    if (!running || !videoEl || !outputCanvas) return
    const vw = videoEl.videoWidth
    const vh = videoEl.videoHeight
    if (vw && vh) {
      if (outputCanvas.width !== vw) outputCanvas.width = vw
      if (outputCanvas.height !== vh) outputCanvas.height = vh
      const ctx = outputCanvas.getContext('2d')
      if (ctx) {
        ctx.filter = 'none'
        ctx.drawImage(videoEl, 0, 0, vw, vh)
        if (!showOriginal) {
          const now = performance.now()
          if (settings.failSafe && (lastDetectOk === 0 || now - lastDetectOk > FAIL_SAFE_MS)) {
            hideFrame(ctx, vw, vh, lastDetectOk === 0 ? 'Starting detector…' : 'Detection unavailable · frame hidden')
          } else {
            for (const track of tracks) {
              if (track.authorized) continue
              drawMask(ctx, track, vw, vh)
            }
          }
        }
        trackFps()
      }
    }
    rafId = requestAnimationFrame(renderFrame)
  }

  /**
   * Merge one detection round into the tracks. Matched boxes are smoothed so the
   * mask grows instantly (never covering less than the new detection) and shrinks
   * gradually; unmatched tracks linger for `lingerMs` so a missed detection does
   * not reveal a face for a frame.
   */
  function updateTracks(found: Box[], w: number, h: number, now: number) {
    const keep = Math.min(0.8, Math.max(0, settings.smoothing))
    const unmatched = new Set(tracks)
    const next: Track[] = []
    for (const box of found) {
      const raw = { x1: box.x1 / w, y1: box.y1 / h, x2: box.x2 / w, y2: box.y2 / h }
      let best: Track | undefined
      let bestIou = MATCH_IOU
      for (const track of unmatched) {
        const overlap = iou(track, raw)
        if (overlap >= bestIou) {
          best = track
          bestIou = overlap
        }
      }
      if (!best) {
        next.push({ ...raw, authorized: box.authorized, lastSeen: now })
        continue
      }
      unmatched.delete(best)
      best.x1 = raw.x1 < best.x1 ? raw.x1 : best.x1 + (raw.x1 - best.x1) * (1 - keep)
      best.y1 = raw.y1 < best.y1 ? raw.y1 : best.y1 + (raw.y1 - best.y1) * (1 - keep)
      best.x2 = raw.x2 > best.x2 ? raw.x2 : best.x2 + (raw.x2 - best.x2) * (1 - keep)
      best.y2 = raw.y2 > best.y2 ? raw.y2 : best.y2 + (raw.y2 - best.y2) * (1 - keep)
      best.authorized = box.authorized
      best.lastSeen = now
      next.push(best)
    }
    for (const track of unmatched) {
      if (now - track.lastSeen <= settings.lingerMs) next.push(track)
    }
    tracks = next
  }

  function iou(a: Omit<Track, 'authorized' | 'lastSeen'>, b: typeof a): number {
    const iw = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1)
    const ih = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1)
    if (iw <= 0 || ih <= 0) return 0
    const inter = iw * ih
    const union = (a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - inter
    return union > 0 ? inter / union : 0
  }

  /** Fail-safe: replace the whole frame with an unrecognizable version plus a notice. */
  function hideFrame(ctx: CanvasRenderingContext2D, vw: number, vh: number, message: string) {
    const pctx = pixelCanvas?.getContext('2d')
    if (pixelCanvas && pctx) {
      const scale = FAIL_SAFE_EDGE / Math.max(vw, vh)
      const sw = Math.max(1, Math.round(vw * scale))
      const sh = Math.max(1, Math.round(vh * scale))
      pixelCanvas.width = sw
      pixelCanvas.height = sh
      pctx.drawImage(ctx.canvas, 0, 0, vw, vh, 0, 0, sw, sh)
      ctx.imageSmoothingEnabled = true
      ctx.drawImage(pixelCanvas, 0, 0, sw, sh, 0, 0, vw, vh)
      ctx.fillStyle = 'rgba(0, 0, 0, 0.45)'
    } else {
      ctx.fillStyle = '#000'
    }
    ctx.fillRect(0, 0, vw, vh)
    ctx.fillStyle = '#fff'
    ctx.font = `600 ${Math.max(14, Math.round(vh / 24))}px system-ui, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(message, vw / 2, vh / 2)
  }

  function drawMask(ctx: CanvasRenderingContext2D, track: Track, vw: number, vh: number) {
    const bw = (track.x2 - track.x1) * vw
    const bh = (track.y2 - track.y1) * vh
    const cx = (track.x1 + track.x2) / 2 * vw
    const cy = (track.y1 + track.y2) / 2 * vh
    let hw = bw / 2 + bw * settings.paddingRatio
    let hh = bh / 2 + bh * settings.paddingRatio

    // Shapes never uncover part of the padded box: the ellipse circumscribes the
    // detected box, and the rounded rect grows so its corner arcs pass through
    // the padded box's corners.
    const shape = new Path2D()
    if (settings.maskShape === 'ellipse') {
      hw = Math.max(hw, (bw / 2) * Math.SQRT2)
      hh = Math.max(hh, (bh / 2) * Math.SQRT2)
      shape.ellipse(cx, cy, hw, hh, 0, 0, Math.PI * 2)
    } else if (settings.maskShape === 'rounded') {
      const radius = 0.2 * Math.min(hw, hh) * 2
      const grow = radius * (1 - Math.SQRT1_2)
      hw += grow
      hh += grow
      shape.roundRect(cx - hw, cy - hh, hw * 2, hh * 2, radius)
    } else {
      shape.rect(cx - hw, cy - hh, hw * 2, hh * 2)
    }

    // Visible part of the shape's bounding box, used as the source region.
    const x = Math.max(0, cx - hw)
    const y = Math.max(0, cy - hh)
    const w = Math.min(vw, cx + hw) - x
    const h = Math.min(vh, cy + hh) - y
    if (w <= 0 || h <= 0) return

    if (settings.method === 'solid') {
      ctx.fillStyle = settings.fillColor
      ctx.fill(shape)
      return
    }

    ctx.save()
    ctx.clip(shape)
    if (settings.method === 'gaussian') {
      // Blur only the clipped region by redrawing the canvas onto itself.
      ctx.filter = `blur(${Math.max(2, settings.blurStrength / 3)}px)`
      ctx.drawImage(ctx.canvas, 0, 0)
    } else if (settings.method === 'emoji') {
      // Pixelate hard first: the sticker's transparent edges must never show the face.
      pixelateRegion(ctx, x, y, w, h, Math.max(settings.pixelBlocks, Math.max(w, h) / EMOJI_BASE_BLOCKS))
    } else {
      pixelateRegion(ctx, x, y, w, h, settings.pixelBlocks)
    }
    ctx.restore()
    ctx.filter = 'none'

    if (settings.method === 'emoji') {
      ctx.font = `${Math.round(Math.max(hw, hh) * 2.2)}px "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(settings.emoji, cx, cy)
    }
  }

  /** Pixelate a region of the canvas in place, in blocks of `blockPx` pixels. Fails closed to black. */
  function pixelateRegion(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    w: number,
    h: number,
    blockPx: number,
  ) {
    const pctx = pixelCanvas?.getContext('2d')
    if (!pixelCanvas || !pctx) {
      ctx.fillStyle = '#000'
      ctx.fillRect(x, y, w, h)
      return
    }
    const blocks = Math.max(1, blockPx)
    const sw = Math.max(1, Math.round(w / blocks))
    const sh = Math.max(1, Math.round(h / blocks))
    pixelCanvas.width = sw
    pixelCanvas.height = sh
    pctx.imageSmoothingEnabled = false
    pctx.drawImage(ctx.canvas, x, y, w, h, 0, 0, sw, sh)
    ctx.imageSmoothingEnabled = false
    ctx.drawImage(pixelCanvas, 0, 0, sw, sh, x, y, w, h)
    ctx.imageSmoothingEnabled = true
  }

  /** Save the current anonymized output frame as a PNG. Never saves the unmasked original. */
  async function takeSnapshot() {
    if (!running || !outputCanvas || showOriginal) return
    try {
      const blob = await toBlob(outputCanvas, 'image/png')
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `projectblur-snapshot-${timestamp()}.png`
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (err) {
      errorMsg = `Snapshot failed: ${(err as Error).message}`
    }
  }

  function timestamp(): string {
    const d = new Date()
    const pad = (n: number) => String(n).padStart(2, '0')
    return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
  }

  function trackFps() {
    const now = performance.now()
    frameStamps.push(now)
    while (frameStamps.length && now - frameStamps[0] > 1000) frameStamps.shift()
    readouts.fps = `${frameStamps.length}`
  }

  function toBlob(canvas: HTMLCanvasElement, type = 'image/jpeg', quality = 0.85): Promise<Blob> {
    return new Promise((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error('capture failed'))),
        type,
        quality,
      )
    })
  }

  const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

  onDestroy(stop)
</script>

<section class="live">
  <!-- Top: video stage. -->
  <div class="stage">
    {#if !running}
      <div class="placeholder">
        <strong>No video source</strong>
        <p>เลือกกล้องหรือแชร์หน้าจอ เบราว์เซอร์จะขออนุญาตก่อน และวิดีโอไม่ออกจากเครื่องนี้</p>
      </div>
    {/if}
    <!-- Hidden source; the visible output is the blurred canvas. -->
    <video bind:this={videoEl} class="hidden" autoplay playsinline muted></video>
    <canvas bind:this={outputCanvas} class="output" class:visible={running} aria-label="Blurred output"></canvas>
    <canvas bind:this={captureCanvas} class="scratch" aria-hidden="true"></canvas>
    <canvas bind:this={pixelCanvas} class="scratch" aria-hidden="true"></canvas>
  </div>

  {#if errorMsg}
    <p class="err">{errorMsg}</p>
  {/if}

  <!-- Bottom: source actions + blur settings. Fields bind the shared `settings`
       state (read live by the hot loop), so tweaks apply instantly. -->
  <div class="panel">
    <div class="actions">
      <div class="group">
        <button class="btn" onclick={startCamera}>Camera</button>
        <button class="btn" onclick={startScreen}>Screen</button>
        <button class="btn" onclick={stop} disabled={!running}>Stop</button>
      </div>
      <div class="group">
        <button class="btn" onclick={takeSnapshot} disabled={!running} title="บันทึกเฟรมที่เบลอแล้วเป็นไฟล์ PNG">
          Snapshot
        </button>
        <button
          class="btn"
          onmousedown={() => (showOriginal = true)}
          onmouseup={() => (showOriginal = false)}
          onmouseleave={() => (showOriginal = false)}
          disabled={!running}
        >
          Hold to show original
        </button>
      </div>
    </div>

    <div class="controls">
      <label class="field" title="ชุดค่าสำเร็จรูป ค่าที่ปรับทั้งหมดถูกจำไว้ในเครื่องนี้อัตโนมัติ">
        <span>Preset</span>
        <select value={currentPresetId()} onchange={(e) => applyPreset(e.currentTarget.value)}>
          <option value="custom" disabled>Custom</option>
          {#each PRESETS as preset (preset.id)}
            <option value={preset.id}>{preset.label}</option>
          {/each}
        </select>
      </label>

      <label class="field">
        <span>Method</span>
        <select bind:value={settings.method}>
          <option value="gaussian">Gaussian blur</option>
          <option value="pixelate">Pixelate</option>
          <option value="solid">Solid fill</option>
          <option value="emoji">Emoji sticker</option>
        </select>
      </label>

      <label class="field">
        <span>Detection detail</span>
        <select bind:value={settings.resolution}>
          <option value={480}>Fast · 480 px</option>
          <option value={640}>Balanced · 640 px</option>
          <option value={960}>Detailed · 960 px</option>
        </select>
      </label>

      {#if settings.method === 'gaussian'}
        <label class="field">
          <span>Blur strength · {settings.blurStrength}</span>
          <input type="range" min="3" max="99" step="2" bind:value={settings.blurStrength} />
        </label>
      {:else if settings.method === 'pixelate'}
        <label class="field">
          <span>Pixel blocks · {settings.pixelBlocks}</span>
          <input type="range" min="1" max="20" step="1" bind:value={settings.pixelBlocks} />
        </label>
      {:else if settings.method === 'emoji'}
        <label class="field">
          <span>Sticker</span>
          <select bind:value={settings.emoji}>
            {#each EMOJIS as emoji (emoji)}
              <option value={emoji}>{emoji}</option>
            {/each}
          </select>
        </label>
      {:else}
        <label class="field">
          <span>Fill colour · {settings.fillColor}</span>
          <input type="color" bind:value={settings.fillColor} />
        </label>
      {/if}

      <label class="field">
        <span>Face coverage · {Math.round(settings.paddingRatio * 100)}%</span>
        <input type="range" min="0" max="0.5" step="0.05" bind:value={settings.paddingRatio} />
      </label>

      <label class="field">
        <span>Mask shape</span>
        <select bind:value={settings.maskShape}>
          <option value="rect">Rectangle</option>
          <option value="rounded">Rounded</option>
          <option value="ellipse">Ellipse</option>
        </select>
      </label>

      <label class="field" title="ความนุ่มของกรอบเมื่อใบหน้าขยับ กรอบขยายทันทีแต่หดช้า จึงไม่ครอบคลุมน้อยกว่าที่ตรวจพบ">
        <span>Smoothing · {Math.round(settings.smoothing * 100)}%</span>
        <input type="range" min="0" max="0.8" step="0.1" bind:value={settings.smoothing} />
      </label>

      <label class="field" title="เบลอต่อที่ตำแหน่งเดิมชั่วครู่เมื่อ detector ตรวจไม่เจอใบหน้า">
        <span>Hold after loss · {settings.lingerMs} ms</span>
        <input type="range" min="0" max="2000" step="100" bind:value={settings.lingerMs} />
      </label>

      <label class="field" title="ตัดใบหน้าที่ความมั่นใจต่ำกว่าค่านี้ มีผลเฉพาะค่าที่สูงกว่า threshold ของ detector (SCRFD ค่าเริ่มต้น 0.50) ค่าสูงลด false blur แต่อาจพลาดใบหน้าจริง">
        <span>Min confidence · {settings.minConfidence === 0 ? 'Default' : settings.minConfidence.toFixed(2)}</span>
        <input type="range" min="0" max="0.95" step="0.05" bind:value={settings.minConfidence} />
      </label>

      <label class="field checkbox" title="ซ่อนทั้งเฟรมเมื่อ detector ไม่ตอบกลับเกิน 2 วินาที หรือยังไม่พร้อม">
        <input type="checkbox" bind:checked={settings.failSafe} />
        <span>Hide frame if detection stops</span>
      </label>

      <label class="field checkbox">
        <input type="checkbox" bind:checked={settings.whitelistEnabled} />
        <span>Keep enrolled faces visible</span>
      </label>
    </div>
  </div>
</section>

<style>
  .live { display: grid; grid-template-rows: minmax(0, 1fr) auto auto; height: 100%; min-height: 0; }
  .stage {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 0;
    padding: 20px;
    background: var(--black);
  }
  .output {
    display: none;
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    border: 1px solid var(--rule);
    background: var(--black);
  }
  .output.visible { display: block; }
  .hidden, .scratch { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; left: -9999px; }
  .placeholder { max-width: 42ch; text-align: center; color: var(--ink-2); line-height: 1.6; }
  .placeholder strong { display: block; margin-bottom: 8px; color: var(--mid); text-transform: uppercase; letter-spacing: 0.1em; }
  .panel {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 14px 18px;
    border-top: 1px solid var(--rule);
    background: var(--black);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    justify-content: space-between;
  }
  .group { display: flex; gap: 8px; }
  .controls {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 14px 18px;
    align-items: end;
  }
  .controls .field.checkbox { flex-direction: row; align-items: center; gap: 10px; min-height: 38px; }
  .controls .field.checkbox input { width: 16px; height: 16px; min-height: 0; accent-color: var(--mid); }
  .controls .field.checkbox span { text-transform: none; letter-spacing: normal; font-size: 0.78rem; color: var(--ink); }
  .err {
    margin: 0;
    padding: 10px 18px;
    background: var(--bright);
    color: var(--black);
    font-weight: 700;
    font-size: 0.8rem;
  }
</style>
