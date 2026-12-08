<script lang="ts">
  import { onMount, onDestroy } from 'svelte'
  import { settings } from '../state.svelte'
  import { getStreamStatus, startStream, stopStream } from '../api'
  import type { StreamStatus } from '../types'

  let source = $state<'screen' | 'camera'>('screen')
  let monitor = $state(1)
  let device = $state(0)
  let size = $state('1280x720')
  let fps = $state(30)
  let detectionMaxEdge = $state(640)

  let status = $state<StreamStatus | null>(null)
  let busy = $state(false)
  let errorMsg = $state('')
  let poll = 0

  const running = $derived(status?.running ?? false)

  onMount(async () => {
    try {
      status = await getStreamStatus()
      if (status.running) startPolling()
    } catch {
      /* backend may be down; the toggle will surface it */
    }
  })

  onDestroy(() => clearInterval(poll))

  function startPolling() {
    clearInterval(poll)
    poll = setInterval(async () => {
      try {
        status = await getStreamStatus()
        if (!status.running) clearInterval(poll)
      } catch {
        clearInterval(poll)
      }
    }, 1000) as unknown as number
  }

  async function toggle() {
    busy = true
    errorMsg = ''
    try {
      if (running) {
        status = await stopStream()
        clearInterval(poll)
      } else {
        const [width, height] = size.split('x').map(Number)
        status = await startStream({
          source,
          monitor,
          device,
          width,
          height,
          fps,
          method: settings.method,
          blurStrength: settings.blurStrength,
          pixelBlocks: settings.pixelBlocks,
          fillColor: settings.fillColor,
          paddingRatio: settings.paddingRatio,
          detectionMaxEdge,
          whitelistEnabled: settings.whitelistEnabled,
        })
        if (status.running) startPolling()
      }
    } catch (err) {
      errorMsg = (err as Error).message
    } finally {
      busy = false
    }
  }
</script>

<div class="wrap">
  <h2>Stream to OBS Studio</h2>
  <p class="lede">
    เผยแพร่กล้อง/หน้าจอที่เบลอแล้วเป็น system virtual camera ใน OBS เลือก
    <strong>Sources › Video Capture Device</strong> แล้วเลือก virtual camera ด้านล่าง
    ProjectBlur ไม่เห็น stream URL หรือ stream key ของคุณ
  </p>

  <div class="grid">
    <label class="field">
      <span>Source</span>
      <select bind:value={source} disabled={running}>
        <option value="screen">Screen</option>
        <option value="camera">Camera</option>
      </select>
    </label>

    {#if source === 'screen'}
      <label class="field">
        <span>Monitor (0 = all)</span>
        <input type="number" min="0" max="8" bind:value={monitor} disabled={running} />
      </label>
    {:else}
      <label class="field">
        <span>Camera index</span>
        <input type="number" min="0" max="8" bind:value={device} disabled={running} />
      </label>
    {/if}

    <label class="field">
      <span>Output size</span>
      <select bind:value={size} disabled={running}>
        <option value="1280x720">1280 × 720</option>
        <option value="1920x1080">1920 × 1080</option>
      </select>
    </label>

    <label class="field">
      <span>Target FPS</span>
      <input type="number" min="1" max="60" bind:value={fps} disabled={running} />
    </label>

    <label class="field">
      <span>Detection detail (px)</span>
      <input type="number" min="160" max="1920" step="80" bind:value={detectionMaxEdge} disabled={running} />
    </label>

    <label class="field">
      <span>Method</span>
      <select bind:value={settings.method} disabled={running}>
        <option value="gaussian">Gaussian blur</option>
        <option value="pixelate">Pixelate</option>
        <option value="solid">Solid fill</option>
        <option value="emoji">Emoji → Pixelate (sticker on Main only)</option>
      </select>
    </label>
  </div>

  <label class="field checkbox">
    <input type="checkbox" bind:checked={settings.whitelistEnabled} disabled={running} />
    <span>Keep enrolled faces visible</span>
  </label>

  <button class="btn primary" onclick={toggle} disabled={busy}>
    {running ? 'Stop virtual camera' : 'Start virtual camera'}
  </button>

  {#if errorMsg}<p class="status error">{errorMsg}</p>{/if}
  {#if status?.error}<p class="status error">{status.error}</p>{/if}

  {#if status && status.running}
    <dl class="stats">
      <div><dt>Device</dt><dd>{status.device || '--'}</dd></div>
      <div><dt>Source</dt><dd>{status.source}</dd></div>
      <div><dt>Output</dt><dd class="mono">{status.width}×{status.height} @ {status.fps}</dd></div>
      {#each Object.entries(status.statistics) as [key, value] (key)}
        <div><dt>{key.replace(/_/g, ' ')}</dt><dd class="mono">{value}</dd></div>
      {/each}
    </dl>
  {/if}

  <p class="note">
    ต้องมี virtual-camera driver ติดตั้งอยู่ก่อน (บน Windows คือตัวที่ OBS Studio 26+ ติดตั้งให้)
    เฟรมถูกเบลอภายใน ProjectBlur ก่อนถึง virtual camera และเมื่อ detection ล้มเหลวจะเผยแพร่จอดำแทนเฟรมดิบ
  </p>
  <p class="note">
    นอกจาก OBS ยังใช้ได้กับโปรแกรมที่อ่านกล้องผ่าน DirectShow หรือ Chrome/Edge เช่น Streamlabs, XSplit,
    vMix, Zoom, Discord, Teams และ Google Meet (ทดสอบแล้วกับ DirectShow, Chrome และ Edge) แต่จะไม่แสดงในแอป
    Camera ของ Windows และแอปที่ใช้ Media Foundation อย่างเดียว
  </p>
</div>

<style>
  .wrap { padding: 24px; max-width: 760px; display: flex; flex-direction: column; gap: 14px; }
  h2 { margin: 0; font-size: 0.9rem; color: var(--mid); }
  .lede { margin: 0; color: var(--ink-2); font-size: 0.85rem; line-height: 1.6; }
  .lede strong { color: var(--ink); }
  .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .field.checkbox { flex-direction: row; align-items: center; gap: 10px; }
  .field.checkbox input { width: 16px; height: 16px; min-height: 0; accent-color: var(--mid); }
  .status { margin: 0; font-size: 0.82rem; }
  .status.error { color: var(--danger); font-weight: 700; }
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 1px;
    margin: 0;
    background: var(--rule);
    border: 1px solid var(--rule);
  }
  .stats div { background: var(--black); padding: 9px 11px; }
  .stats dt { margin: 0 0 3px; font-size: 0.56rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ink-2); }
  .stats dd { margin: 0; font-size: 0.85rem; color: var(--mid); }
  .note { margin: 0; color: var(--ink-2); font-size: 0.75rem; line-height: 1.5; }
  @media (max-width: 640px) { .grid { grid-template-columns: 1fr 1fr; } }
</style>
