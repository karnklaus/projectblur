<script lang="ts">
  import { onMount } from 'svelte'
  import {
    listWhitelist,
    enrollFace,
    updateWhitelist,
    removeWhitelist,
  } from '../api'
  import type { Identity } from '../types'

  let identities = $state<Identity[]>([])
  let threshold = $state(0)

  // Enrol form.
  let name = $state('')
  let note = $state('')
  let consent = $state('')
  let file = $state<File | null>(null)
  let busy = $state(false)
  let statusMsg = $state('')
  let isError = $state(false)

  onMount(refresh)

  async function refresh() {
    try {
      const data = await listWhitelist()
      identities = data.identities
      threshold = data.threshold
    } catch (err) {
      isError = true
      statusMsg = (err as Error).message
    }
  }

  function onFile(event: Event) {
    file = (event.target as HTMLInputElement).files?.[0] ?? null
  }

  async function enrol() {
    if (!file || !name.trim()) return
    busy = true
    isError = false
    statusMsg = ''
    try {
      const identity = await enrollFace(file, {
        label: name.trim(),
        note,
        consentRecordedAt: consent,
      })
      statusMsg = `เพิ่ม "${identity.label}" แล้ว (${identity.reference_count} รูปอ้างอิง)`
      name = ''
      note = ''
      consent = ''
      file = null
      const input = document.querySelector<HTMLInputElement>('#wl-file')
      if (input) input.value = ''
      await refresh()
    } catch (err) {
      isError = true
      statusMsg = (err as Error).message
    } finally {
      busy = false
    }
  }

  async function toggle(identity: Identity) {
    try {
      await updateWhitelist(identity.label, { enabled: !identity.enabled })
      await refresh()
    } catch (err) {
      isError = true
      statusMsg = (err as Error).message
    }
  }

  async function remove(identity: Identity) {
    if (!confirm(`ลบ "${identity.label}" และรูปอ้างอิงทั้งหมด?`)) return
    try {
      await removeWhitelist(identity.label)
      await refresh()
    } catch (err) {
      isError = true
      statusMsg = (err as Error).message
    }
  }
</script>

<div class="wrap">
  <section class="panel">
    <h2>Enrol a face</h2>
    <p class="lede">
      นำเข้าภาพชัดของคนหนึ่งคน เก็บเฉพาะ embedding เท่านั้น — ไม่เก็บ/ส่งคืน/บันทึกภาพต้นฉบับ
    </p>

    <label class="field">
      <span>Name</span>
      <input type="text" maxlength="64" bind:value={name} placeholder="ใครคนนี้?" />
    </label>
    <label class="field">
      <span>Note (optional)</span>
      <input type="text" maxlength="200" bind:value={note} placeholder="บทบาท / ทีม" />
    </label>
    <label class="field">
      <span>Consent recorded (optional)</span>
      <input type="date" bind:value={consent} />
    </label>
    <label class="field">
      <span>Reference photo (exactly one face)</span>
      <input id="wl-file" type="file" accept="image/jpeg,image/png,image/webp" onchange={onFile} />
    </label>

    <button class="btn primary" onclick={enrol} disabled={!file || !name.trim() || busy}>
      {busy ? 'Enrolling…' : 'Import from file'}
    </button>
    {#if statusMsg}<p class="status" class:error={isError}>{statusMsg}</p>{/if}
    <p class="hint">
      ถ่ายหลายมุม/หลายสภาพแสง คนที่ลงทะเบียนจากภาพหน้าตรงภาพเดียวอาจถูกเบลอเมื่อหันหน้า
      (similarity threshold ปัจจุบัน = {threshold})
    </p>
  </section>

  <section class="panel">
    <h2>Enrolled people</h2>
    <table class="people">
      <thead>
        <tr><th>Name</th><th class="num">Photos</th><th>Note</th><th class="num">Visible</th><th class="num">Actions</th></tr>
      </thead>
      <tbody>
        {#if identities.length === 0}
          <tr><td colspan="5" class="empty">ยังไม่มีใครลงทะเบียน — ทุกคนในเฟรมถูกเบลอ</td></tr>
        {:else}
          {#each identities as person (person.label)}
            <tr class:suspended={!person.enabled}>
              <td>{person.label}</td>
              <td class="num mono">{person.reference_count}</td>
              <td>{person.note}</td>
              <td class="num">{person.enabled ? 'Yes' : 'No'}</td>
              <td class="num actions">
                <button class="btn small" onclick={() => toggle(person)}>
                  {person.enabled ? 'Disable' : 'Enable'}
                </button>
                <button class="btn small danger" onclick={() => remove(person)}>Remove</button>
              </td>
            </tr>
          {/each}
        {/if}
      </tbody>
    </table>
  </section>
</div>

<style>
  .wrap {
    display: grid;
    grid-template-columns: minmax(280px, 380px) minmax(0, 1fr);
    gap: 1px;
    min-height: 100%;
    background: var(--rule);
  }
  .panel { background: var(--black); padding: 24px; }
  .panel:first-child { display: flex; flex-direction: column; gap: 12px; }
  h2 { margin: 0 0 4px; font-size: 0.82rem; color: var(--mid); }
  .lede { margin: 0 0 6px; font-size: 0.78rem; line-height: 1.6; color: var(--ink-2); }
  .hint { margin: 6px 0 0; font-size: 0.72rem; line-height: 1.5; color: var(--ink-2); }
  .status { margin: 0; font-size: 0.8rem; color: var(--ink-2); }
  .status.error { color: var(--danger); font-weight: 700; }

  .people { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
  .people th {
    text-align: left; padding: 8px; border-bottom: 1px solid var(--rule);
    font-size: 0.6rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-2);
  }
  .people td { padding: 9px 8px; border-bottom: 1px solid var(--rule); vertical-align: middle; }
  .people tr.suspended td { opacity: 0.45; }
  .num { text-align: center; }
  .empty { padding: 24px 8px; color: var(--ink-2); }
  .actions { display: flex; gap: 6px; justify-content: center; }
  .btn.small { min-height: 30px; padding: 5px 9px; font-size: 0.68rem; }
  .btn.small.danger:hover:not(:disabled) { border-color: var(--danger); color: var(--danger); }

  @media (max-width: 720px) { .wrap { grid-template-columns: 1fr; } }
</style>
