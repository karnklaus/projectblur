<script lang="ts">
  import { ui, toggleTheme } from '../state.svelte'
</script>

<button
  class="theme-toggle"
  type="button"
  aria-pressed={ui.theme === 'light'}
  aria-label={ui.theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
  title="Toggle light and dark mode"
  onclick={toggleTheme}
>
  {#if ui.theme === 'light'}
    <svg class="ic" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
      <circle cx="10" cy="10" r="3.4" />
      <path d="M10 1.5v2.2M10 16.3v2.2M1.5 10h2.2M16.3 10h2.2M4.1 4.1l1.6 1.6M14.3 14.3l1.6 1.6M15.9 4.1l-1.6 1.6M5.7 14.3l-1.6 1.6" />
    </svg>
  {:else}
    <svg class="ic" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
      <path d="M16.5 11.7A6.5 6.5 0 0 1 8.3 3.5a6.5 6.5 0 1 0 8.2 8.2Z" />
    </svg>
  {/if}
</button>

<style>
  .theme-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 8px 12px;
    background: transparent;
    border: 1px solid var(--deep);
    border-radius: 2px;
    color: var(--ink-2);
    cursor: pointer;
    transition: color 0.14s var(--ease);
  }
  .theme-toggle:hover { color: var(--mid); }
  .ic { width: 17px; height: 17px; }
</style>
