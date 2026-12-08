<script lang="ts">
  import { settings } from '../state.svelte'
  import { blurVideo } from '../api'

  const OUTPUT_FORMATS = ['mp4', 'mkv', 'mov', 'avi']

  let file = $state<File | null>(null)
  let outputFormat = $state('mp4')
  let busy = $state(false)
  let statusMsg = $state('')
  let isError = $state(false)
  let downloadUrl = $state('')
  let downloadName = $state('')

  function onFile(event: Event) {
    const input = event.target as HTMLInputElement
    file = input.files?.[0] ?? null
    statusMsg = ''
    isError = false
    revoke()
  }

  function extensionOf(name: string): string {
    const dot = name.lastIndexOf('.')
    return dot >= 0 ? name.slice(dot + 1).toLowerCase() : 'mp4'
  }

  async function run() {
    if (!file) return
    busy = true
    isError = false
    statusMsg = 'Processing… เฟรมทั้งหมดถูกตรวจและเบลอบน CPU อาจใช้เวลาสำหรับคลิปยาว'
    revoke()
    try {
      const result = await blurVideo(file, {
        inputFormat: extensionOf(file.name),
        outputFormat,
        method: settings.method,
        blurStrength: settings.blurStrength,
        pixelBlocks: settings.pixelBlocks,
        fillColor: settings.fillColor,
        paddingRatio: settings.paddingRatio,
        whitelistEnabled: settings.whitelistEnabled,
      })
      downloadUrl = URL.createObjectURL(result.blob)
      downloadName = result.filename
      statusMsg = `เสร็จแล้ว · ${result.frames} เฟรม · ตรวจพบ ${result.facesDetected} ใบหน้า`
    } catch (err) {
      isError = true
      statusMsg = (err as Error).message
    } finally {
      busy = false
    }
  }

  function revoke() {
    if (downloadUrl) {
      URL.revokeObjectURL(downloadUrl)
      downloadUrl = ''
    }
  }
</script>

<div class="wrap">
  <h2>Blur a video file</h2>
  <p class="lede">
    อัปโหลดคลิป ทุกใบหน้าจะถูกเบลอเฟรมต่อเฟรมแล้ว export เป็นวิดีโอใหม่ ประมวลผลในหน่วยความจำ
    ไม่เก็บไฟล์ต้นฉบับ และไม่ถอดเสียง (ไฟล์ผลลัพธ์จึงเงียบ)
  </p>

  <label class="field">
    <span>Video file</span>
    <input
      type="file"
      accept="video/*,.mp4,.mov,.m4v,.avi,.mkv,.webm,.mpeg,.mpg,.wmv,.flv"
      onchange={onFile}
    />
  </label>

  <div class="row">
    <label class="field">
      <span>Export format</span>
      <select bind:value={outputFormat}>
        {#each OUTPUT_FORMATS as fmt (fmt)}
          <option value={fmt}>{fmt.toUpperCase()}</option>
        {/each}
      </select>
    </label>

    <label class="field">
      <span>Method</span>
      <select bind:value={settings.method}>
        <option value="gaussian">Gaussian blur</option>
        <option value="pixelate">Pixelate</option>
        <option value="solid">Solid fill</option>
        <option value="emoji">Emoji → Pixelate (sticker on Main only)</option>
      </select>
    </label>
  </div>

  <div class="row">
    {#if settings.method === 'gaussian'}
      <label class="field">
        <span>Blur strength · {settings.blurStrength}</span>
        <input type="range" min="3" max="99" step="2" bind:value={settings.blurStrength} />
      </label>
    {:else if settings.method === 'pixelate' || settings.method === 'emoji'}
      <label class="field">
        <span>Pixel blocks · {settings.pixelBlocks}</span>
        <input type="range" min="1" max="20" step="1" bind:value={settings.pixelBlocks} />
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
  </div>

  <label class="field checkbox">
    <input type="checkbox" bind:checked={settings.whitelistEnabled} />
    <span>Keep enrolled faces visible</span>
  </label>

  <button class="btn primary" onclick={run} disabled={!file || busy}>
    {busy ? 'Processing…' : 'Blur and export'}
  </button>

  {#if busy}<progress class="prog"></progress>{/if}
  {#if statusMsg}<p class="status" class:error={isError}>{statusMsg}</p>{/if}
  {#if downloadUrl}
    <a class="btn" href={downloadUrl} download={downloadName}>Download {downloadName}</a>
  {/if}
</div>

<style>
  .wrap { padding: 24px; max-width: 640px; display: flex; flex-direction: column; gap: 14px; }
  h2 { margin: 0; font-size: 0.9rem; color: var(--mid); }
  .lede { margin: 0; color: var(--ink-2); font-size: 0.85rem; line-height: 1.6; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .field.checkbox { flex-direction: row; align-items: center; gap: 10px; }
  .field.checkbox input { width: 16px; height: 16px; min-height: 0; accent-color: var(--mid); }
  .prog { width: 100%; }
  .status { margin: 0; font-size: 0.82rem; color: var(--ink-2); line-height: 1.5; }
  .status.error { color: var(--danger); font-weight: 700; }
  a.btn { text-decoration: none; align-self: flex-start; }
  @media (max-width: 560px) { .row { grid-template-columns: 1fr; } }
</style>
