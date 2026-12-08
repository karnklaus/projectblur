<script lang="ts">
  import { ui, readouts } from './lib/state.svelte'
  import type { TabId } from './lib/types'
  import LiveView from './lib/views/LiveView.svelte'
  import VideoView from './lib/views/VideoView.svelte'
  import StreamView from './lib/views/StreamView.svelte'
  import WhitelistView from './lib/views/WhitelistView.svelte'
  import SettingsView from './lib/views/SettingsView.svelte'

  const tabs: { id: TabId; label: string }[] = [
    { id: 'live', label: 'Main' },
    { id: 'video', label: 'Video' },
    { id: 'stream', label: 'Stream' },
    { id: 'whitelist', label: 'Whitelist' },
    { id: 'settings', label: 'Settings' },
  ]
</script>

<div class="bench">
  <aside class="sidebar">
    <div class="lockup">
      <svg class="mark" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
        <rect x="1.5" y="3.5" width="17" height="13" rx="1" />
        <path d="M6 16.5V9.5h8v7" fill="currentColor" stroke="none" />
      </svg>
      <h1>ProjectBlur</h1>
    </div>

    <div class="nav" role="tablist" aria-label="Sections">
      {#each tabs as tab (tab.id)}
        <button
          class="nav-item"
          type="button"
          role="tab"
          aria-selected={ui.activeTab === tab.id}
          onclick={() => (ui.activeTab = tab.id)}
        >
          {tab.label}
        </button>
      {/each}
    </div>
  </aside>

  <main class="view">
    {#if ui.activeTab === 'live'}
      <LiveView />
    {:else if ui.activeTab === 'video'}
      <VideoView />
    {:else if ui.activeTab === 'stream'}
      <StreamView />
    {:else if ui.activeTab === 'whitelist'}
      <WhitelistView />
    {:else if ui.activeTab === 'settings'}
      <SettingsView />
    {/if}
  </main>

  <footer class="stats">
    <dl class="readouts">
      <div class="readout"><dt>Status</dt><dd>{readouts.status}</dd></div>
      <div class="readout"><dt>Faces blurred</dt><dd class="mono">{readouts.facesBlurred}</dd></div>
      <div class="readout"><dt>Source</dt><dd>{readouts.source}</dd></div>
      <div class="readout"><dt>Frame rate</dt><dd class="mono">{readouts.fps}</dd></div>
    </dl>
  </footer>
</div>

<style>
  .bench {
    display: grid;
    grid-template-columns: 200px minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr) auto;
    grid-template-areas:
      "sidebar main"
      "stats stats";
    height: 100dvh;
    background: var(--bench);
  }

  /* ---- left sidebar ---- */
  .sidebar {
    grid-area: sidebar;
    display: flex;
    flex-direction: column;
    border-right: 1px solid var(--rule);
    background: var(--black);
    min-height: 0;
  }

  .lockup {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 16px 18px;
    border-bottom: 1px solid var(--rule);
  }
  .mark { width: 22px; height: 22px; color: var(--mid); flex-shrink: 0; }
  h1 { margin: 0; font-size: 0.76rem; color: var(--mid); white-space: nowrap; }

  .nav { display: flex; flex-direction: column; padding: 8px 0; }
  .nav-item {
    padding: 12px 18px;
    background: transparent;
    border: 0;
    border-left: 2px solid transparent;
    color: var(--ink-2);
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    text-align: left;
    cursor: pointer;
    white-space: nowrap;
  }
  .nav-item:hover { color: var(--mid); background: var(--charcoal); }
  .nav-item[aria-selected="true"] {
    color: var(--black);
    background: var(--mid);
    border-left-color: var(--bright);
  }

  /* ---- main content ---- */
  .view { grid-area: main; min-height: 0; overflow: auto; }

  /* ---- bottom stats bar (compact) ---- */
  .stats {
    grid-area: stats;
    border-top: 1px solid var(--rule);
    background: var(--black);
  }
  .readouts {
    display: flex;
    flex-wrap: wrap;
    margin: 0;
  }
  .readout {
    display: flex;
    align-items: baseline;
    gap: 6px;
    padding: 6px 16px;
    min-width: 0;
    border-right: 1px solid var(--rule);
  }
  .readout dt {
    margin: 0;
    font-size: 0.56rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink-2);
    white-space: nowrap;
  }
  .readout dd {
    margin: 0;
    font-size: 0.78rem;
    color: var(--mid);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  @media (max-width: 720px) {
    .bench {
      grid-template-columns: 1fr;
      grid-template-rows: auto minmax(0, 1fr) auto;
      grid-template-areas:
        "sidebar"
        "main"
        "stats";
    }
    .sidebar { flex-direction: row; align-items: stretch; }
    .lockup { border-bottom: 0; border-right: 1px solid var(--rule); }
    .nav { flex-direction: row; padding: 0; overflow-x: auto; }
    .nav-item { border-left: 0; border-bottom: 2px solid transparent; min-height: 52px; }
    .nav-item[aria-selected="true"] { border-left-color: transparent; border-bottom-color: var(--bright); }
  }
</style>
