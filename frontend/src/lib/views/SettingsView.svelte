<script lang="ts">
  import { onMount } from 'svelte'
  import { resetSettings, settings, ui } from '../state.svelte'
  import { getExecutionProviders } from '../api'
  import ThemeToggle from '../components/ThemeToggle.svelte'
  import type { ExecutionProviderInfo } from '../types'

  let epInfo = $state<ExecutionProviderInfo | null>(null)
  let epError = $state('')

  onMount(refreshEp)

  async function refreshEp() {
    epError = ''
    try {
      epInfo = await getExecutionProviders(settings.executionProvider)
    } catch (err) {
      epError = (err as Error).message
    }
  }
</script>

<div class="wrap">
  <h2>Settings</h2>
  <p class="lede">
    ค่าเบลอ/ตรวจจับที่ปรับบ่อย (Method, detail, strength, face coverage, whitelist) ย้ายไปอยู่ที่ dock
    ในแท็บ Main แล้ว หน้านี้เก็บค่าระดับระบบอย่าง Execution provider ไว้
  </p>

  <div class="grid">
    <label class="field">
      <span>Execution provider</span>
      <select bind:value={settings.executionProvider} onchange={refreshEp}>
        <option value="auto">Auto (แนะนำ)</option>
        <option value="cpu">CPU</option>
        <option value="gpu">GPU · DirectML</option>
      </select>
    </label>

    <div class="field">
      <span>Appearance</span>
      <div class="theme-row">
        <ThemeToggle />
        <span class="theme-name">{ui.theme === 'light' ? 'Light mode' : 'Dark mode'}</span>
      </div>
    </div>
  </div>

  <div class="reset">
    <button class="btn" onclick={() => { resetSettings(); void refreshEp() }}>Reset all settings</button>
    <p class="note">ค่าที่ปรับในทุกแท็บถูกจำไว้ในเครื่องนี้ (localStorage) ปุ่มนี้คืนค่าเริ่มต้นทั้งหมด</p>
  </div>

  {#if epError}
    <p class="note error">Execution providers: {epError}</p>
  {:else if epInfo}
    <div class="ep">
      <div><dt>Active provider</dt><dd class="mono">{epInfo.active}</dd></div>
      <div><dt>Available (ONNX Runtime)</dt><dd class="mono">{epInfo.available.join(', ') || '—'}</dd></div>
      <div><dt>GPU (DirectML) available</dt><dd>{epInfo.gpu_available ? 'Yes' : 'No'}</dd></div>
    </div>
    <p class="note">
      ค่านี้รายงานความสามารถของ ONNX Runtime บนเครื่องนี้ (fail-safe: ถ้า GPU ใช้ไม่ได้จะถอยไป CPU
      อัตโนมัติ) การเร่งด้วย DirectML จะมีผลเมื่อ detector/embedder ทำงานผ่าน ONNX Runtime
      ซึ่งจะเดินสายจริงหลังผลวัดโมเดล (EXP-006)
    </p>
  {/if}
</div>

<style>
  .wrap { padding: 24px; max-width: 720px; }
  h2 { margin: 0 0 4px; font-size: 0.9rem; color: var(--mid); }
  .lede { margin: 0 0 20px; color: var(--ink-2); font-size: 0.85rem; line-height: 1.6; }
  .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  .grid > .field { display: flex; flex-direction: column; gap: 6px; }
  .grid > .field > span {
    font-size: 0.62rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-2);
  }
  .theme-row { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; }
  .theme-name { font-size: 0.85rem; color: var(--ink); }
  .reset { margin-top: 20px; }
  .reset .note { margin-top: 8px; }
  .note { margin: 20px 0 0; color: var(--ink-2); font-size: 0.75rem; line-height: 1.5; }
  .note.error { color: var(--danger); font-weight: 700; }
  .ep {
    margin-top: 20px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 1px;
    background: var(--rule);
    border: 1px solid var(--rule);
  }
  .ep div { background: var(--black); padding: 9px 11px; }
  .ep dt { font-size: 0.56rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ink-2); }
  .ep dd { margin: 4px 0 0; font-size: 0.82rem; color: var(--mid); word-break: break-word; }
  @media (max-width: 620px) { .grid { grid-template-columns: 1fr; } }
</style>
